"""
app/api/v1/endpoints/feedback.py
POST /feedback - nhân sự xác nhận / chỉnh sửa mã HS Code cuối cùng.
Phản hồi này được lưu lại làm dữ liệu lịch sử phê duyệt (Bee Logistics history),
phục vụ tái sử dụng cho tầng Retrieval (nguồn tri thức thứ hai).
"""
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.data.db.repositories.submission_repository import SubmissionRepository
from app.dependencies import get_db
from app.workers.tasks.notify_tasks import notify_feedback_recorded

router = APIRouter()


class FeedbackRequest(BaseModel):
    submission_id: str
    final_hs_code: str = Field(..., description="Mã HS Code do nhân sự xác nhận cuối cùng")
    was_suggestion_correct: bool = Field(
        ..., description="Gợi ý Top-5 có chứa mã đúng hay không"
    )
    comment: str | None = None


class FeedbackResponse(BaseModel):
    submission_id: str
    recorded: bool


@router.post("", response_model=FeedbackResponse)
def submit_feedback(
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    """Ghi nhận phản hồi và đẩy job đồng bộ dữ liệu vào kho lịch sử phê duyệt."""
    repo = SubmissionRepository(db)
    repo.record_feedback(
        submission_id=payload.submission_id,
        final_hs_code=payload.final_hs_code,
        was_suggestion_correct=payload.was_suggestion_correct,
        comment=payload.comment,
    )

    notify_feedback_recorded.delay(payload.submission_id)

    return FeedbackResponse(submission_id=payload.submission_id, recorded=True)
