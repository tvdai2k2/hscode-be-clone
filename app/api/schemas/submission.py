"""
app/api/schemas/submission.py
Pydantic schemas cho việc tiếp nhận thông tin hàng hóa (submission).
"""
from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class SubmissionInputType(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    BARCODE = "barcode"
    DOCUMENT = "document"


class SubmissionStatus(str, Enum):
    PENDING = "pending"
    EXTRACTING = "extracting"
    SEARCHING = "searching"
    RANKING = "ranking"
    DONE = "done"
    FAILED = "failed"


class SubmissionCreateRequest(BaseModel):
    """Payload gửi lên khi tạo một submission mới."""

    description: str | None = Field(None, description="Mô tả hàng hóa dạng text (nếu có)")
    input_types: list[SubmissionInputType] = Field(
        default_factory=lambda: [SubmissionInputType.TEXT]
    )
    # File ảnh/barcode/chứng từ được upload riêng qua multipart, submission
    # chỉ giữ tham chiếu (file_ids) sau khi upload thành công.
    file_ids: list[str] = Field(default_factory=list)


class SubmissionCreateResponse(BaseModel):
    submission_id: UUID
    status: SubmissionStatus
    created_at: datetime


class SubmissionStatusResponse(BaseModel):
    submission_id: UUID
    status: SubmissionStatus
    updated_at: datetime
    message: str | None = None
