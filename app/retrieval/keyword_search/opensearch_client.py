"""
app/retrieval/keyword_search/opensearch_client.py
Client tìm kiếm từ khóa (BM25) trên OpenSearch, giúp không bỏ sót
thuật ngữ chuyên ngành / tên riêng mà semantic search có thể bỏ lỡ.
"""
from opensearchpy import OpenSearch
from opensearchpy.helpers import bulk

from app.config import get_settings

settings = get_settings()

# Mapping khớp với các field được truy vấn trong search(): description, product_name, keywords.
INDEX_MAPPING = {
    "mappings": {
        "properties": {
            "hs_code": {"type": "keyword"},
            "description": {"type": "text"},
            "product_name": {"type": "text"},
            "keywords": {"type": "text"},
            "source": {"type": "keyword"},
        }
    }
}


class OpenSearchKeywordClient:
    """Wrapper tìm kiếm BM25 trên OpenSearch cho dữ liệu HS Code."""

    def __init__(self) -> None:
        self.client = OpenSearch(
            hosts=[{"host": settings.OPENSEARCH_HOST, "port": settings.OPENSEARCH_PORT}],
            use_ssl=False,
            timeout=settings.OPENSEARCH_TIMEOUT,
        )
        self.index = settings.OPENSEARCH_INDEX

    def index_exists(self) -> bool:
        return bool(self.client.indices.exists(index=self.index))

    def ensure_index(self) -> None:
        """Tạo index với mapping nếu chưa tồn tại (idempotent)."""
        if not self.index_exists():
            self.client.indices.create(index=self.index, body=INDEX_MAPPING)

    def bulk_index(self, documents: list[dict]) -> int:
        """
        Nạp một lô document vào index. Mỗi document cần các key
        doc_id / hs_code / description / source (product_name, keywords là tùy chọn).
        doc_id phải là duy nhất trên toàn bộ dataset để việc nạp lại là idempotent
        và các lô sau không ghi đè lô trước.
        Trả về số document đã ghi thành công.
        """
        actions = [
            {
                "_index": self.index,
                "_id": doc["doc_id"],
                "_source": {k: v for k, v in doc.items() if k != "doc_id"},
            }
            for doc in documents
        ]
        succeeded, _ = bulk(self.client, actions, refresh=False)
        return succeeded

    def search(self, query_text: str, top_k: int = 15) -> list[dict]:
        """Trả về top_k kết quả theo điểm BM25 khớp với query_text."""
        body = {
            "size": top_k,
            "query": {
                "multi_match": {
                    "query": query_text,
                    "fields": ["description^2", "product_name", "keywords"],
                    "type": "best_fields",
                }
            },
        }
        resp = self.client.search(index=self.index, body=body, ignore_unavailable=True)

        return [
            {
                "hs_code": hit["_source"].get("hs_code"),
                "description": hit["_source"].get("description"),
                "source": hit["_source"].get("source"),
                "keyword_score": hit["_score"],
            }
            for hit in resp["hits"]["hits"]
        ]
