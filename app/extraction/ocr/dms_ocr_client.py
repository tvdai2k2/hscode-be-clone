"""
app/extraction/ocr/dms_ocr_client.py
Client gọi dịch vụ DMS OCR để trích xuất text từ chứng từ:
Invoice, Packing List, Certificate of Origin (C/O), Catalogue.
"""
import httpx
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import get_settings

settings = get_settings()


class DMSOCRClient:
    """Client HTTP đơn giản cho DMS OCR (self-host nội bộ)."""

    def __init__(self, base_url: str | None = None, api_key: str | None = None) -> None:
        self.base_url = base_url or settings.DMS_OCR_ENDPOINT
        self.api_key = api_key or settings.DMS_OCR_API_KEY

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def extract(self, file_id: str) -> dict:
        """
        Gửi file (theo file_id đã upload) tới DMS OCR, trả về text thô
        cùng loại chứng từ được phát hiện (invoice/packing_list/co/catalogue).
        """
        logger.debug(f"Calling DMS OCR for file_id={file_id}")
        with httpx.Client(timeout=30) as client:
            resp = client.post(
                self.base_url,
                json={"file_id": file_id},
                headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else {},
            )
            resp.raise_for_status()
            data = resp.json()

        return {
            "source_type": "ocr",
            "file_id": file_id,
            "document_type": data.get("document_type", "unknown"),
            "raw_text": data.get("text", ""),
            "fields": data.get("fields", {}),  # ví dụ: {"item_description": "...", "hs_code": "..."}
            "confidence": data.get("confidence"),
        }
