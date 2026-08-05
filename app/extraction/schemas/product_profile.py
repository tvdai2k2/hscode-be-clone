"""
app/extraction/schemas/product_profile.py
Mô hình dữ liệu "Hồ sơ hàng hóa" (ProductProfile) - đầu ra thống nhất
của tầng 3, là đầu vào chung cho tầng 4 (Retrieval) và tầng 5 (Ranking),
bất kể nguồn gốc dữ liệu là text, ảnh, barcode hay chứng từ.
"""
from pydantic import BaseModel, Field, ValidationInfo, field_validator

# Các trường text do LLM sinh ra, cần ép kiểu vì model nhỏ hay trả list/số/object.
LLM_TEXT_FIELDS = (
    "product_name",
    "description",
    "material",
    "function",
    "brand",
    "origin_country",
)


def _to_text(value: object) -> str:
    """Gộp giá trị LLM trả về thành một chuỗi text."""
    if isinstance(value, dict):
        return ", ".join(f"{key}: {_to_text(item)}" for key, item in value.items())
    if isinstance(value, (list, tuple, set)):
        parts = [_to_text(item) for item in value if item is not None]
        return ", ".join(part for part in parts if part)
    return str(value).strip()


class ExtractionSource(BaseModel):
    """Ghi lại nguồn gốc của một mẩu thông tin trong profile (để truy vết)."""

    source_type: str  # "text" | "ocr" | "vision" | "barcode"
    file_id: str | None = None
    confidence: float | None = None


class ProductProfile(BaseModel):
    """Hồ sơ hàng hóa chuẩn hóa, sẵn sàng cho embedding & tìm kiếm."""

    submission_id: str
    product_name: str | None = Field(None, description="Tên sản phẩm chuẩn hóa")
    description: str = Field(..., description="Mô tả tổng hợp, dùng để vector hóa")
    material: str | None = Field(None, description="Chất liệu / thành phần chính")
    function: str | None = Field(None, description="Công dụng / chức năng chính")
    brand: str | None = None
    origin_country: str | None = None
    gs1_gtin: str | None = Field(None, description="Mã GTIN/UPC từ barcode nếu có")
    hs_code_candidates_hint: list[str] = Field(
        default_factory=list, description="Gợi ý mã HS thô nếu tìm thấy trong chứng từ"
    )
    attributes: dict[str, str] = Field(
        default_factory=dict, description="Thuộc tính bổ sung do LLM chuẩn hóa"
    )
    sources: list[ExtractionSource] = Field(default_factory=list)

    @field_validator(*LLM_TEXT_FIELDS, mode="before")
    @classmethod
    def _coerce_text_field(cls, value: object, info: ValidationInfo) -> str | None:
        """
        LLM nhỏ thường trả list hoặc object cho trường text
        (vd material=['rau', 'củ', 'lá']). Gộp lại thành chuỗi thay vì để
        pydantic báo lỗi làm sập cả pipeline ở tầng bóc tách.
        """
        if isinstance(value, str):
            return value
        empty = "" if info.field_name == "description" else None
        if value is None:
            return empty
        return _to_text(value) or empty

    @field_validator("attributes", mode="before")
    @classmethod
    def _coerce_attributes(cls, value: object) -> dict[str, str]:
        """attributes khai báo dict[str, str] nhưng LLM có thể trả object lồng nhau."""
        if not isinstance(value, dict):
            return {}
        return {str(key): _to_text(item) for key, item in value.items() if item is not None}
