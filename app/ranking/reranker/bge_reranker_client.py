"""
app/ranking/reranker/bge_reranker_client.py
Reranker BGE-reranker-v2-m3 (self-host): đánh giá độ liên quan chi tiết
giữa query và từng ứng viên, ưu tiên độ chính xác (precision) để
tinh lọc 10-15 ứng viên xuống còn Top-5.
"""
from functools import lru_cache

from app.config import get_settings

settings = get_settings()


@lru_cache
def _load_reranker():
    from FlagEmbedding import FlagReranker

    return FlagReranker(settings.RERANKER_MODEL_NAME, use_fp16=True)


class BGERerankerClient:
    """Wrapper chấm điểm liên quan (relevance score) query <-> candidate."""

    def __init__(self) -> None:
        self.model = _load_reranker()

    def rerank(self, query: str, candidates: list[dict], top_k: int = 5) -> list[dict]:
        """
        candidates: list các dict có key 'description' (mô tả HS Code ứng viên).
        Trả về top_k candidates đã sắp xếp lại theo rerank_score giảm dần.
        """
        pairs = [[query, c["description"]] for c in candidates]
        scores = self.model.compute_score(pairs, normalize=True)

        for candidate, score in zip(candidates, scores):
            candidate["rerank_score"] = float(score)

        ranked = sorted(candidates, key=lambda c: c["rerank_score"], reverse=True)
        return ranked[:top_k]
