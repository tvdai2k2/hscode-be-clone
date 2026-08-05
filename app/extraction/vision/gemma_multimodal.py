"""
app/extraction/vision/gemma_multimodal.py
Client gọi Gemma multimodal (tự host qua vLLM/TGI, OpenAI-compatible endpoint)
để phân tích ảnh và mô tả đặc điểm hàng hóa.
"""
import base64

from openai import OpenAI

from app.config import get_settings

settings = get_settings()

VISION_PROMPT = (
    "Bạn là chuyên gia phân loại hàng hóa xuất nhập khẩu. "
    "Hãy mô tả sản phẩm trong ảnh: tên sản phẩm, chất liệu, công dụng chính, "
    "đặc điểm nhận dạng nổi bật. Trả lời ngắn gọn bằng tiếng Việt, dạng JSON với "
    "các khóa: product_name, material, function, notable_features."
)


class GemmaVisionClient:
    """Client cho mô hình thị giác Gemma multimodal, self-host nội bộ."""

    def __init__(self) -> None:
        self.client = OpenAI(base_url=settings.VISION_ENDPOINT, api_key=settings.LLM_API_KEY)

    def describe_product(self, file_id: str) -> dict:
        """
        Đọc ảnh theo file_id (đã lưu tại storage nội bộ), gửi kèm prompt
        tới Gemma multimodal, parse JSON trả về.
        """
        image_b64 = self._load_image_base64(file_id)

        response = self.client.chat.completions.create(
            model=settings.LLM_MODEL_NAME,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": VISION_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
                        },
                    ],
                }
            ],
            temperature=0.1,
        )

        raw = response.choices[0].message.content
        return {
            "source_type": "vision",
            "file_id": file_id,
            "raw_output": raw,
        }

    @staticmethod
    def _load_image_base64(file_id: str) -> str:
        """Đọc file ảnh từ storage nội bộ và encode base64. TODO: kết nối storage thật."""
        storage_path = f"/mnt/storage/uploads/{file_id}"
        with open(storage_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
