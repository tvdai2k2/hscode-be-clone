"""
app/retrieval/vector_search/qdrant_client.py
Client tìm kiếm ngữ nghĩa (semantic search) trên Qdrant vector database.
Chứa dữ liệu HS Code quốc gia và lịch sử phê duyệt Bee Logistics đã vector hóa.
"""
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, PointStruct, VectorParams, Distance

from app.config import get_settings

settings = get_settings()


class QdrantSearchClient:
    """Wrapper thao tác với Qdrant: tạo collection, upsert điểm, tìm kiếm vector."""

    def __init__(self) -> None:
        self.client = QdrantClient(
            host=settings.QDRANT_HOST,
            port=settings.QDRANT_PORT,
            timeout=settings.QDRANT_TIMEOUT,
        )
        self.collection = settings.QDRANT_COLLECTION

    def collection_exists(self) -> bool:
        return self.collection in [c.name for c in self.client.get_collections().collections]

    def ensure_collection(self, vector_size: int = 1024) -> None:
        """Tạo collection nếu chưa tồn tại (idempotent)."""
        existing = [c.name for c in self.client.get_collections().collections]
        if self.collection not in existing:
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    def upsert(self, points: list[PointStruct]) -> None:
        self.client.upsert(collection_name=self.collection, points=points)

    def search(
        self,
        query_vector: list[float],
        top_k: int = 15,
        source_filter: str | None = None,
    ) -> list[dict]:
        """
        Tìm top_k điểm gần nhất về mặt ngữ nghĩa.
        source_filter: lọc theo 'national_tariff' hoặc 'bee_logistics_history' nếu cần.
        """
        query_filter = None
        if source_filter:
            query_filter = Filter(must=[{"key": "source", "match": {"value": source_filter}}])

        hits = self.client.search(
            collection_name=self.collection,
            query_vector=query_vector,
            limit=top_k,
            query_filter=query_filter,
        )
        return [
            {
                "hs_code": hit.payload.get("hs_code"),
                "description": hit.payload.get("description"),
                "source": hit.payload.get("source"),
                "semantic_score": hit.score,
            }
            for hit in hits
        ]
