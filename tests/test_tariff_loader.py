"""
tests/test_tariff_loader.py
Kiểm tra logic dựng mô tả phân cấp cho danh mục HS Code.
Chạy: python -m tests.test_tariff_loader   (hoặc pytest nếu có)

Fixture mô phỏng đúng các đặc điểm thật của dữ liệu export:
  - tên mã con là nhãn tương đối ('- - - Tươi hoặc ướp lạnh')
  - cây thiếu cấp trung gian nên hai mã khác nhau có cùng đường dẫn
  - mã lá nằm trực tiếp dưới mã 4 số, không qua mã 6 số
  - mã trùng lặp, và mã 7 số không theo chuẩn 4/6/8
"""
from app.data.vectorstore.tariff_loader import (
    _clean_name,
    _heading_codes,
    _path_text,
    build_tariff_records,
)

ITEMS = [
    {"id": 1, "ma": "0306", "ten": "Động vật giáp xác, đã hoặc chưa bóc mai, vỏ"},
    {"id": 2, "ma": "030633", "ten": "- - Cua, ghẹ:"},
    {"id": 3, "ma": "03063311", "ten": "- - - - Sống"},
    {"id": 4, "ma": "03063391", "ten": "- - - - Sống"},
    {"id": 5, "ma": "030639", "ten": "- - Loại khác:"},
    {"id": 6, "ma": "03063920", "ten": "- - - Tươi hoặc ướp lạnh"},
    {"id": 7, "ma": "8461", "ten": "Máy bào, máy bào ngang, máy xọc"},
    {"id": 8, "ma": "84615000", "ten": "- Máy cưa hoặc máy cắt đứt"},
    {"id": 9, "ma": "846190", "ten": "- Loại khác:"},
    {"id": 10, "ma": "84619020", "ten": "- - Máy bào"},
    {"id": 11, "ma": "9849170", "ten": "- - Gương chiếu hậu dùng cho xe"},
    {"id": 12, "ma": "03063920", "ten": "- - - Bản trùng lặp"},
]
# Giữ bản đầu tiên khi mã trùng, giống cách build_tariff_records xử lý.
BY_CODE: dict[str, dict] = {}
for _item in ITEMS:
    BY_CODE.setdefault(_item["ma"], _item)


def test_clean_name_strips_dashes_and_colon():
    assert _clean_name("- - - Tươi hoặc ướp lạnh") == "Tươi hoặc ướp lạnh"
    assert _clean_name("- - Cua, ghẹ:") == "Cua, ghẹ"
    assert _clean_name("Động vật giáp xác") == "Động vật giáp xác"


def test_heading_codes_detects_non_declarable_levels():
    headings = _heading_codes(set(BY_CODE))
    assert "0306" in headings and "030633" in headings and "030639" in headings
    assert "846190" in headings and "8461" in headings
    # Mã lá không được coi là mã nhóm
    assert "03063920" not in headings and "84615000" not in headings


def test_path_text_builds_full_hierarchy():
    assert _path_text("03063920", BY_CODE) == (
        "Động vật giáp xác, đã hoặc chưa bóc mai, vỏ > Loại khác > Tươi hoặc ướp lạnh"
    )
    # Mã lá 8 số nằm trực tiếp dưới mã 4 số (không có mã 6 số trung gian)
    assert _path_text("84615000", BY_CODE) == (
        "Máy bào, máy bào ngang, máy xọc > Máy cưa hoặc máy cắt đứt"
    )
    # Mã 7 số không có cha trong danh mục -> chỉ còn tên của chính nó
    assert _path_text("9849170", BY_CODE) == "Gương chiếu hậu dùng cho xe"


def test_ambiguous_siblings_share_path_but_stay_separate_records():
    """
    Cây thiếu cấp trung gian nên 03063311 và 03063391 có cùng mô tả.
    Chấp nhận được, miễn là vẫn là hai record riêng với hs_code khác nhau
    để tầng rerank/LLM phân định; không được để mất mã.
    """
    records = {r["hs_code"]: r for r in build_tariff_records(ITEMS)}
    assert records["03063311"]["description"] == records["03063391"]["description"]
    assert records["03063311"]["uid"] != records["03063391"]["uid"]


def test_build_records_keeps_only_leaves_and_drops_duplicates():
    records = build_tariff_records(ITEMS)
    codes = sorted(r["hs_code"] for r in records)
    assert codes == [
        "03063311",
        "03063391",
        "03063920",
        "84615000",
        "84619020",
        "9849170",
    ]
    # Mã trùng chỉ tạo một record
    assert sum(1 for r in records if r["hs_code"] == "03063920") == 1
    assert all(r["source"] == "national_tariff" for r in records)


def test_include_headings_adds_group_codes():
    records = build_tariff_records(ITEMS, include_headings=True)
    codes = {r["hs_code"] for r in records}
    assert {"0306", "030633", "030639", "8461", "846190"} <= codes


if __name__ == "__main__":
    failures = 0
    for name, func in sorted(globals().items()):
        if not name.startswith("test_") or not callable(func):
            continue
        try:
            func()
            print(f"PASS  {name}")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL  {name}: {exc}")
    print(f"\n{failures} failed")
    raise SystemExit(1 if failures else 0)
