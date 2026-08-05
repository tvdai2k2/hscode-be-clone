"""
app/api/schemas/suggestion.py
Pydantic schemas cho kết quả gợi ý mã HS Code (Top-5).
"""
from uuid import UUID

from pydantic import BaseModel, Field


class HSCodeSuggestion(BaseModel):
    """Một ứng viên mã HS Code trong Top-5 kết quả trả về."""

    hs_code: str = Field(..., description="Mã HS Code, ví dụ '8471.30.00'")
    description_vi: str = Field(..., description="Mô tả tiếng Việt của mã HS")
    confidence: float = Field(..., ge=0, le=1, description="Độ tin cậy 0-1")
    reasoning: str = Field(..., description="Lý do LLM lựa chọn mã này")
    legal_reference: str | None = Field(
        None, description="Căn cứ tham chiếu: thông tư, biểu thuế, án lệ phân loại..."
    )
    source: str = Field(
        "national_tariff", description="Nguồn: 'national_tariff' hoặc 'bee_logistics_history'"
    )


class SuggestionResponse(BaseModel):
    submission_id: UUID
    suggestions: list[HSCodeSuggestion]
    candidate_count: int = Field(..., description="Số ứng viên trước khi rerank (10-15)")
