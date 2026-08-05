"""
app/core/exceptions.py
Các exception nghiệp vụ dùng chung, để endpoints/tasks phân biệt lỗi rõ ràng
thay vì bắt Exception chung chung.
"""


class HSCodeBackendError(Exception):
    """Base exception cho toàn bộ hệ thống."""


class ExtractionError(HSCodeBackendError):
    """Lỗi trong quá trình bóc tách (OCR/CV/Barcode) - tầng 3."""


class RetrievalError(HSCodeBackendError):
    """Lỗi trong quá trình tìm kiếm ứng viên - tầng 4."""


class RankingError(HSCodeBackendError):
    """Lỗi trong quá trình xếp hạng/sinh giải thích - tầng 5."""


class SubmissionNotFoundError(HSCodeBackendError):
    """Không tìm thấy submission theo id yêu cầu."""
