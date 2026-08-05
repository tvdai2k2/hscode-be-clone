"""
app/data/vectorstore/tariff_loader.py
Nạp dữ liệu nền cho tầng 4 (tìm kiếm ứng viên) vào Qdrant + OpenSearch:
  - Danh mục HS Code quốc gia từ export JSON phân trang (source='national_tariff')
  - Dữ liệu khai báo lịch sử từ CSV (source='bee_logistics_history')

Chạy như job riêng, KHÔNG gọi trong request/pipeline:
    python -m app.data.vectorstore.tariff_loader --bootstrap-only
    python -m app.data.vectorstore.tariff_loader --json-dir /data/hscode
    python -m app.data.vectorstore.tariff_loader --csv /data/declarations.csv

Job có checkpoint nên dừng giữa chừng vẫn chạy tiếp được từ vị trí cũ.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import sys
import uuid

from loguru import logger
from qdrant_client.models import PointStruct

from app.retrieval.embedding.bge_m3_client import BGEM3EmbeddingClient
from app.retrieval.keyword_search.opensearch_client import OpenSearchKeywordClient
from app.retrieval.vector_search.qdrant_client import QdrantSearchClient

SOURCE_TARIFF = "national_tariff"
SOURCE_HISTORY = "bee_logistics_history"

# Các cấp mã tồn tại trong danh mục: 4 số (nhóm), 6 số (phân nhóm), 8 số (mã khai báo).
PARENT_CODE_LENGTHS = (6, 4)


def _clean_name(raw: str) -> str:
    """
    Bỏ tiền tố gạch đầu dòng biểu thị cấp bậc ('- - - Tươi hoặc ướp lạnh')
    và dấu ':' cuối câu để lấy tên thuần của mã.
    """
    return raw.lstrip("- ").rstrip(":").strip()


def _parent_code(code: str, by_code: dict[str, dict]) -> str | None:
    """Trả về mã cha gần nhất có mặt trong danh mục theo tiền tố: 8 số -> 6 số -> 4 số."""
    for length in PARENT_CODE_LENGTHS:
        if len(code) > length and code[:length] in by_code:
            return code[:length]
    return None


def _path_text(code: str, by_code: dict[str, dict]) -> str:
    """
    Dựng mô tả đầy đủ bằng cách nối tên của cả chuỗi cha.
    Cần thiết vì tên của mã con là nhãn tương đối, đứng một mình vô nghĩa:
    '03063920' có ten='- - - Tươi hoặc ướp lạnh' -> 'Động vật giáp xác... > Loại khác > Tươi hoặc ướp lạnh'
    """
    chain: list[str] = []
    current: str | None = code
    visited: set[str] = set()

    while current and current not in visited:
        visited.add(current)
        name = _clean_name(by_code[current]["ten"])
        if name:
            chain.append(name)
        current = _parent_code(current, by_code)

    return " > ".join(reversed(chain))


def _heading_codes(codes: set[str]) -> set[str]:
    """Mã là tiền tố của một mã dài hơn => là nhóm/phân nhóm, không phải mã khai báo được."""
    headings = set()
    for code in codes:
        for length in PARENT_CODE_LENGTHS:
            if len(code) > length and code[:length] in codes:
                headings.add(code[:length])
    return headings


def read_tariff_json(directory: str) -> list[dict]:
    """Đọc toàn bộ file JSON phân trang trong thư mục, bỏ trùng theo id."""
    files = sorted(glob.glob(os.path.join(directory, "*.json")))
    if not files:
        raise FileNotFoundError(f"Không tìm thấy file JSON nào trong {directory}")

    items: dict[int, dict] = {}
    for path in files:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        if payload.get("error_status") != "success":
            raise ValueError(f"{path}: export không thành công - {payload.get('error_message')!r}")
        for item in payload["data"]["items"]:
            items[item["id"]] = item

    logger.info(f"Đọc {len(files)} file JSON -> {len(items)} mã (đã bỏ trùng theo id).")
    return list(items.values())


def build_tariff_records(items: list[dict], include_headings: bool = False) -> list[dict]:
    """
    Chuyển item thô thành record sẵn sàng index, với description là đường dẫn phân cấp đầy đủ.
    Mặc định chỉ lấy mã lá vì chỉ mã lá mới khai báo được; gợi ý một mã nhóm là không dùng được.
    """
    by_code: dict[str, dict] = {}
    duplicates = 0
    for item in items:
        code = (item.get("ma") or "").strip()
        if not code or not (item.get("ten") or "").strip():
            continue
        if code in by_code:
            duplicates += 1
            continue
        by_code[code] = item

    if duplicates:
        logger.warning(f"Bỏ qua {duplicates} mã trùng lặp trong danh mục.")

    headings = _heading_codes(set(by_code))
    records: list[dict] = []
    for code, item in by_code.items():
        if not include_headings and code in headings:
            continue
        description = _path_text(code, by_code)
        if not description:
            continue
        records.append(
            {
                "uid": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{SOURCE_TARIFF}:{item['id']}")),
                "hs_code": code,
                "description": description,
                "leaf_name": _clean_name(item["ten"]),
                "source": SOURCE_TARIFF,
            }
        )

    records.sort(key=lambda record: record["hs_code"])
    logger.info(
        f"{len(by_code)} mã ({len(headings)} mã nhóm) -> tạo {len(records)} record để index."
    )
    return records


def read_declarations_csv(path: str, limit: int | None = None) -> list[dict]:
    """
    Đọc CSV khai báo lịch sử (cột description, hs_code). Mô tả ở đây là hàng thật
    do người dùng nhập nên dùng trực tiếp, không cần dựng path.
    """
    records: list[dict] = []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for row_no, row in enumerate(csv.DictReader(fh)):
            code = (row.get("hs_code") or "").strip()
            description = (row.get("description") or "").strip()
            if not code or not description:
                continue
            records.append(
                {
                    "uid": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{SOURCE_HISTORY}:{row_no}")),
                    "hs_code": code,
                    "description": description,
                    "leaf_name": description,
                    "source": SOURCE_HISTORY,
                }
            )
            if limit and len(records) >= limit:
                break

    logger.info(f"Đọc {len(records)} bản ghi khai báo từ {path}.")
    return records


def _read_checkpoint(path: str | None, source: str, total: int) -> int:
    """Số record đã index xong. Trả về 0 nếu dataset đã đổi kích thước (checkpoint không còn hợp lệ)."""
    if not path or not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as fh:
        entry = json.load(fh).get(source) or {}
    if entry.get("total") != total:
        logger.warning("Kích thước dataset đã thay đổi, bỏ checkpoint cũ và index lại từ đầu.")
        return 0
    return int(entry.get("done", 0))


def _write_checkpoint(path: str | None, source: str, total: int, done: int) -> None:
    if not path:
        return
    data = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    data[source] = {"total": total, "done": done}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def bootstrap_stores() -> None:
    """Tạo collection Qdrant và index OpenSearch nếu chưa có (idempotent)."""
    qdrant = QdrantSearchClient()
    opensearch = OpenSearchKeywordClient()
    qdrant.ensure_collection()
    opensearch.ensure_index()
    logger.info(
        f"Sẵn sàng: Qdrant collection '{qdrant.collection}', OpenSearch index '{opensearch.index}'."
    )


def index_records(
    records: list[dict],
    source: str,
    batch_size: int = 128,
    checkpoint_path: str | None = None,
    collection: str | None = None,
    use_opensearch: bool = True,
) -> int:
    """Embed và nạp record vào Qdrant (semantic) và OpenSearch (BM25) theo từng lô."""
    if not records:
        logger.warning("Không có record nào để index.")
        return 0

    embedder = BGEM3EmbeddingClient()
    qdrant = QdrantSearchClient(collection=collection)
    qdrant.ensure_collection()
    opensearch = None
    if use_opensearch:
        opensearch = OpenSearchKeywordClient()
        opensearch.ensure_index()
    logger.info(
        f"Đích: Qdrant collection '{qdrant.collection}'"
        + (f", OpenSearch index '{opensearch.index}'" if opensearch else ", bỏ qua OpenSearch")
    )

    total = len(records)
    start = _read_checkpoint(checkpoint_path, source, total)
    if start >= total:
        logger.info(f"'{source}' đã index xong {total} record theo checkpoint, bỏ qua.")
        return 0
    if start:
        logger.info(f"Tiếp tục '{source}' từ record {start}/{total} theo checkpoint.")

    for offset in range(start, total, batch_size):
        batch = records[offset : offset + batch_size]
        vectors = embedder.embed([record["description"] for record in batch])

        qdrant.upsert(
            [
                PointStruct(
                    id=record["uid"],
                    vector=vector,
                    payload={
                        "hs_code": record["hs_code"],
                        "description": record["description"],
                        "source": record["source"],
                    },
                )
                for record, vector in zip(batch, vectors)
            ]
        )
        opensearch.bulk_index(
            [
                {
                    "doc_id": record["uid"],
                    "hs_code": record["hs_code"],
                    "description": record["description"],
                    "product_name": record["leaf_name"],
                    "keywords": record["hs_code"],
                    "source": record["source"],
                }
                for record in batch
            ]
        )

        done = offset + len(batch)
        _write_checkpoint(checkpoint_path, source, total, done)
        logger.info(f"[{source}] đã index {done}/{total} record.")

    return total - start


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Nạp dữ liệu HS Code vào Qdrant + OpenSearch.")
    parser.add_argument("--json-dir", help="Thư mục chứa các file JSON danh mục HS Code")
    parser.add_argument("--csv", help="File CSV khai báo lịch sử (cột description, hs_code)")
    parser.add_argument("--limit", type=int, help="Chỉ nạp N record đầu (dùng để thử nhanh)")
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument(
        "--checkpoint",
        default="/tmp/hs_index_checkpoint.json",
        help="File lưu tiến độ để resume; truyền rỗng để tắt",
    )
    parser.add_argument(
        "--include-headings",
        action="store_true",
        help="Index cả mã nhóm/phân nhóm (mặc định chỉ index mã lá khai báo được)",
    )
    parser.add_argument(
        "--bootstrap-only",
        action="store_true",
        help="Chỉ tạo collection/index rỗng rồi thoát, không nạp dữ liệu",
    )
    args = parser.parse_args(argv)

    if args.bootstrap_only:
        bootstrap_stores()
        return 0

    if not args.json_dir and not args.csv:
        parser.error("cần ít nhất một trong --json-dir, --csv, hoặc --bootstrap-only")

    checkpoint = args.checkpoint or None

    if args.json_dir:
        records = build_tariff_records(
            read_tariff_json(args.json_dir), include_headings=args.include_headings
        )
        if args.limit:
            records = records[: args.limit]
        index_records(records, SOURCE_TARIFF, args.batch_size, checkpoint)

    if args.csv:
        records = read_declarations_csv(args.csv, limit=args.limit)
        index_records(records, SOURCE_HISTORY, args.batch_size, checkpoint)

    return 0


if __name__ == "__main__":
    sys.exit(main())
