"""
app/ranking/generation/llm_explainer.py
Dùng Gemma (self-host) để sinh độ tin cậy, lý do phân loại và
căn cứ tham chiếu (thông tư/biểu thuế/án lệ phân loại) cho mỗi
mã HS Code trong Top-5 đã được rerank.
"""
import json

from loguru import logger
from openai import OpenAI

from app.config import get_settings
from app.extraction.schemas.product_profile import ProductProfile

settings = get_settings()

# Các khóa mà model hay bọc list kết quả vào thay vì trả list thẳng.
RESULT_KEYS = ("results", "suggestions", "candidates", "data", "items")

EXPLAIN_PROMPT = """Bạn là chuyên gia phân loại mã HS Code hải quan Việt Nam.

Hồ sơ hàng hóa:
{profile}

Ứng viên mã HS Code (đã qua rerank theo độ liên quan):
{candidates}

Với MỖI ứng viên, hãy đánh giá và trả về JSON dạng list, mỗi phần tử gồm các khóa:
hs_code, confidence (0-1), reasoning (lý do phân loại ngắn gọn bằng tiếng Việt),
legal_reference (căn cứ tham chiếu nếu xác định được, có thể null).
Chỉ trả về JSON, không thêm giải thích khác."""


class LLMExplainer:
    """Sinh giải thích & độ tin cậy cho các ứng viên HS Code bằng LLM self-host."""

    def __init__(self) -> None:
        self.client = OpenAI(
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
            timeout=settings.LLM_TIMEOUT,
        )

    def explain(self, profile: ProductProfile, candidates: list[dict]) -> list[dict]:
        prompt = EXPLAIN_PROMPT.format(
            profile=profile.model_dump_json(indent=2),
            candidates=json.dumps(candidates, ensure_ascii=False, indent=2),
        )

        response = self.client.chat.completions.create(
            model=settings.LLM_MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            response_format={"type": "json_object"},
        )

        return self._normalize(response.choices[0].message.content)

    @staticmethod
    def _normalize(content: str | None) -> list[dict]:
        """
        Chuẩn hóa output LLM về list dict có hs_code.
        Model nhỏ thường trả sai cấu trúc (dict thay vì list, thiếu khóa, JSON hỏng);
        giải thích chỉ là phần làm giàu nên sai cấu trúc phải bỏ qua, không được
        làm sập pipeline - tầng trên đã có sẵn fallback về rerank_score.
        """
        try:
            parsed = json.loads(content or "")
        except json.JSONDecodeError:
            logger.warning("LLM trả về JSON không hợp lệ, bỏ qua phần giải thích.")
            return []

        if isinstance(parsed, dict):
            for key in RESULT_KEYS:
                if isinstance(parsed.get(key), list):
                    parsed = parsed[key]
                    break
            else:
                # Trả về một phần tử đơn lẻ thay vì list
                parsed = [parsed] if parsed.get("hs_code") else []

        if not isinstance(parsed, list):
            logger.warning(f"LLM trả về cấu trúc không dùng được: {type(parsed).__name__}")
            return []

        explanations = [item for item in parsed if isinstance(item, dict) and item.get("hs_code")]
        if not explanations:
            logger.warning("LLM không trả về phần tử nào có hs_code, bỏ qua phần giải thích.")
        return explanations
