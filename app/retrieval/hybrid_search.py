"""
app/retrieval/hybrid_search.py
Tầng 4: Tìm kiếm ứng viên. Kết hợp Semantic search (Qdrant/BGE-M3) và
Keyword search (OpenSearch/BM25) để tối đa hóa độ phủ (recall),
trả về 10-15 mã HS Code ứng viên cho tầng Rerank.
"""
from app.config import get_settings
from app.extraction.schemas.product_profile import ProductProfile
from app.retrieval.embedding.bge_m3_client import BGEM3EmbeddingClient
from app.retrieval.keyword_search.opensearch_client import OpenSearchKeywordClient
from app.retrieval.vector_search.qdrant_client import QdrantSearchClient

settings = get_settings()


class HybridRetriever:
    """Kết hợp kết quả semantic (Qdrant) và keyword (OpenSearch) qua weighted score."""

    def __init__(self) -> None:
        self.embedding_client = BGEM3EmbeddingClient()
        self.vector_client = QdrantSearchClient()
        self.keyword_client = OpenSearchKeywordClient()

    def search(self, profile: ProductProfile, top_k: int | None = None) -> list[dict]:
        top_k = top_k or settings.CANDIDATE_TOP_K
        query_text = self._build_query_text(profile)

        # Semantic search
        query_vector = self.embedding_client.embed_one(query_text)
        semantic_hits = self.vector_client.search(query_vector, top_k=top_k * 2)

        # Keyword search (BM25)
        keyword_hits = self.keyword_client.search(query_text, top_k=top_k * 2)

        merged = self._merge_and_rank(semantic_hits, keyword_hits)
        return merged[:top_k]

    @staticmethod
    def _build_query_text(profile: ProductProfile) -> str:
        parts = [profile.product_name, profile.description, profile.material, profile.function]
        return " | ".join(p for p in parts if p)

    def _merge_and_rank(self, semantic_hits: list[dict], keyword_hits: list[dict]) -> list[dict]:
        """
        Hợp nhất 2 danh sách theo hs_code, tính điểm tổng hợp:
        score = w_semantic * semantic_score_norm + w_keyword * keyword_score_norm
        """
        combined: dict[str, dict] = {}

        max_semantic = max((h["semantic_score"] for h in semantic_hits), default=1) or 1
        for hit in semantic_hits:
            combined[hit["hs_code"]] = {
                **hit,
                "semantic_score_norm": hit["semantic_score"] / max_semantic,
                "keyword_score_norm": 0.0,
            }

        max_keyword = max((h["keyword_score"] for h in keyword_hits), default=1) or 1
        for hit in keyword_hits:
            existing = combined.get(hit["hs_code"], {**hit, "semantic_score_norm": 0.0})
            existing["keyword_score_norm"] = hit["keyword_score"] / max_keyword
            existing.setdefault("description", hit.get("description"))
            existing.setdefault("source", hit.get("source"))
            combined[hit["hs_code"]] = existing

        ranked = sorted(
            combined.values(),
            key=lambda h: (
                settings.HYBRID_SEMANTIC_WEIGHT * h.get("semantic_score_norm", 0.0)
                + settings.HYBRID_KEYWORD_WEIGHT * h.get("keyword_score_norm", 0.0)
            ),
            reverse=True,
        )
        return ranked
