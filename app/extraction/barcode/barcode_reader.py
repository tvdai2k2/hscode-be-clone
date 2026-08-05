"""
app/extraction/barcode/barcode_reader.py
Đọc mã vạch/QR từ ảnh (pyzbar) và tra cứu thông tin sản phẩm
tương ứng qua GS1/UPC database.
"""
import httpx
from PIL import Image
from pyzbar.pyzbar import decode as zbar_decode


class BarcodeReader:
    """Đọc barcode/QR và tra cứu GS1/UPC."""

    GS1_LOOKUP_URL = "https://api.gs1.example/v1/gtin"  # TODO: thay bằng dịch vụ tra cứu thật

    def read_and_lookup(self, file_id: str) -> dict:
        image_path = f"/mnt/storage/uploads/{file_id}"
        codes = self._decode_barcodes(image_path)

        if not codes:
            return {"source_type": "barcode", "file_id": file_id, "found": False}

        gtin = codes[0]
        product_info = self._lookup_gtin(gtin)

        return {
            "source_type": "barcode",
            "file_id": file_id,
            "found": True,
            "gtin": gtin,
            "product_info": product_info,
        }

    @staticmethod
    def _decode_barcodes(image_path: str) -> list[str]:
        image = Image.open(image_path)
        decoded = zbar_decode(image)
        return [d.data.decode("utf-8") for d in decoded]

    def _lookup_gtin(self, gtin: str) -> dict:
        """Tra cứu thông tin sản phẩm theo mã GTIN/UPC."""
        try:
            with httpx.Client(timeout=10) as client:
                resp = client.get(self.GS1_LOOKUP_URL, params={"gtin": gtin})
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPError:
            return {}
