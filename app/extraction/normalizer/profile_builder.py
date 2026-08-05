"""
app/extraction/normalizer/profile_builder.py
Dùng LLM (Gemma tự host) để hợp nhất & chuẩn hóa các kết quả bóc tách thô
(OCR + Vision + Barcode + mô tả text người dùng nhập) thành một
ProductProfile duy nhất, thống nhất cho toàn bộ pipeline phía sau.
"""
import json

from openai import OpenAI

from app.config import get_settings
from app.extraction.schemas.product_profile import ExtractionSource, ProductProfile

settings = get_settings()

NORMALIZE_PROMPT = """Bạn nhận được các mẩu thông tin thô về một mặt hàng cần thông quan,
đến từ nhiều nguồn khác nhau (mô tả người dùng, OCR chứng từ, phân tích ảnh, tra cứu barcode).
Hãy hợp nhất chúng thành một hồ sơ hàng hóa duy nhất, nhất quán.

Dữ liệu thô:
{raw_data}

Trả lời CHỈ bằng JSON với các khóa:
product_name, description, material, function, brand, origin_country, attributes (object)."""


class ProfileBuilder:
    """Chuẩn hóa dữ liệu bóc tách thô thành ProductProfile bằng LLM."""

    def __init__(self) -> None:
        self.client = OpenAI(base_url=settings.LLM_BASE_URL, api_key=settings.LLM_API_KEY)

    def build_from_submission(self, submission) -> ProductProfile:
        """Thu thập kết quả extraction đã lưu của submission rồi build profile."""
        raw_extractions = submission.raw_extractions or []
        if submission.description:
            raw_extractions.append({"source_type": "text", "raw_text": submission.description})
        return self.build(raw_extractions, submission_id=str(submission.id))

    def build(self, raw_extractions: list[dict], submission_id: str = "") -> ProductProfile:
        prompt = NORMALIZE_PROMPT.format(raw_data=json.dumps(raw_extractions, ensure_ascii=False))

        response = self.client.chat.completions.create(
            model=settings.LLM_MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        parsed = json.loads(response.choices[0].message.content)

        sources = [
            ExtractionSource(
                source_type=item.get("source_type", "unknown"),
                file_id=item.get("file_id"),
                confidence=item.get("confidence"),
            )
            for item in raw_extractions
        ]

        return ProductProfile(
            submission_id=submission_id,
            product_name=parsed.get("product_name"),
            description=parsed.get("description", ""),
            material=parsed.get("material"),
            function=parsed.get("function"),
            brand=parsed.get("brand"),
            origin_country=parsed.get("origin_country"),
            attributes=parsed.get("attributes", {}),
            sources=sources,
        )
