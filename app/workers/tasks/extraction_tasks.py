"""
app/workers/tasks/extraction_tasks.py
Celery tasks cho tầng 3 (Bóc tách & chuẩn hóa): OCR chứng từ, phân tích ảnh (CV),
đọc barcode. Kết quả thô sau đó được chuẩn hóa thành ProductProfile.
"""
from loguru import logger

from app.extraction.barcode.barcode_reader import BarcodeReader
from app.extraction.normalizer.profile_builder import ProfileBuilder
from app.extraction.ocr.dms_ocr_client import DMSOCRClient
from app.extraction.vision.gemma_multimodal import GemmaVisionClient
from app.workers.celery_app import celery_app


@celery_app.task(name="extraction.ocr_document", bind=True, max_retries=3)
def extract_from_document(self, file_id: str) -> dict:
    """OCR chứng từ (Invoice / Packing List / C/O / Catalogue) qua DMS OCR."""
    try:
        client = DMSOCRClient()
        return client.extract(file_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"OCR failed for file {file_id}: {exc}, retrying...")
        raise self.retry(exc=exc, countdown=5)


@celery_app.task(name="extraction.vision_analyze", bind=True, max_retries=3)
def analyze_image(self, file_id: str) -> dict:
    """Phân tích ảnh sản phẩm bằng Gemma multimodal (tự host)."""
    try:
        client = GemmaVisionClient()
        return client.describe_product(file_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Vision analysis failed for file {file_id}: {exc}, retrying...")
        raise self.retry(exc=exc, countdown=5)


@celery_app.task(name="extraction.barcode_lookup")
def lookup_barcode(file_id: str) -> dict:
    """Đọc mã vạch/QR và tra cứu thông tin GS1/UPC tương ứng."""
    reader = BarcodeReader()
    return reader.read_and_lookup(file_id)


@celery_app.task(name="extraction.build_profile")
def build_product_profile(raw_extractions: list[dict]) -> dict:
    """
    Gộp & chuẩn hóa kết quả thô (OCR + CV + Barcode) thành một
    ProductProfile thống nhất, dùng chung cho các bước Retrieval/Ranking.
    """
    builder = ProfileBuilder()
    profile = builder.build(raw_extractions)
    return profile.model_dump()
