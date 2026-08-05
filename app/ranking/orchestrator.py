"""
app/ranking/orchestrator.py
Tầng 5: Xếp hạng & sinh gợi ý. Điều phối: Rerank (BGE-reranker-v2-m3)
-> Generate (Gemma LLM sinh lý do & căn cứ) -> đóng gói Top-5 kết quả.
"""
from app.config import get_settings
from app.extraction.schemas.product_profile import ProductProfile
from app.ranking.generation.llm_explainer import LLMExplainer
from app.ranking.reranker.bge_reranker_client import BGERerankerClient

settings = get_settings()


class SuggestionOrchestrator:
    """Điều phối luồng: candidates (10-15) -> rerank -> Top-5 -> giải thích LLM."""

    def __init__(self) -> None:
        self.reranker = BGERerankerClient()
        self.explainer = LLMExplainer()

    def rank_and_explain(self, profile: ProductProfile, candidates: list[dict]) -> dict:
        query_text = profile.description or profile.product_name or ""

        top_candidates = self.reranker.rerank(
            query=query_text, candidates=candidates, top_k=settings.FINAL_TOP_K
        )

        explanations = self.explainer.explain(profile, top_candidates)
        explanation_by_code = {e["hs_code"]: e for e in explanations}

        suggestions = []
        for candidate in top_candidates:
            explanation = explanation_by_code.get(candidate["hs_code"], {})
            suggestions.append(
                {
                    "hs_code": candidate["hs_code"],
                    "description_vi": candidate.get("description", ""),
                    "confidence": explanation.get("confidence", candidate.get("rerank_score", 0.0)),
                    "reasoning": explanation.get("reasoning", ""),
                    "legal_reference": explanation.get("legal_reference"),
                    "source": candidate.get("source", "national_tariff"),
                }
            )

        return {
            "suggestions": suggestions,
            "candidate_count": len(candidates),
        }
