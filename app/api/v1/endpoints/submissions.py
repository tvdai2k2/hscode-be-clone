"""
app/api/v1/endpoints/submissions.py
POST /submissions - tiếp nhận thông tin hàng hóa (mô tả/ảnh/barcode/chứng từ)
và khởi chạy pipeline bất đồng bộ (extraction -> retrieval -> ranking).
"""
from uuid import uuid4

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.submission import (
    SubmissionCreateRequest,
    SubmissionCreateResponse,
    SubmissionStatus,
    SubmissionStatusResponse,
)
from app.data.db.repositories.submission_repository import SubmissionRepository
from app.dependencies import get_db
from app.workers.tasks.pipeline_tasks import run_suggestion_pipeline

router = APIRouter()


@router.post("", response_model=SubmissionCreateResponse, status_code=201)
def create_submission(
    payload: SubmissionCreateRequest,
    db: Session = Depends(get_db),
) -> SubmissionCreateResponse:
    """
    Tạo một submission mới, lưu vào DB với trạng thái PENDING,
    rồi đẩy tác vụ xử lý sang Celery (OCR/CV/Barcode -> Retrieval -> Rerank -> Generate).
    """
    repo = SubmissionRepository(db)
    submission = repo.create(
        description=payload.description,
        input_types=[t.value for t in payload.input_types],
        file_ids=payload.file_ids,
    )

    # Đẩy job bất đồng bộ, tránh block request/response chính
    run_suggestion_pipeline.delay(str(submission.id))

    return SubmissionCreateResponse(
        submission_id=submission.id,
        status=SubmissionStatus.PENDING,
        created_at=submission.created_at,
    )


@router.get("/{submission_id}/status", response_model=SubmissionStatusResponse)
def get_submission_status(
    submission_id: str,
    db: Session = Depends(get_db),
) -> SubmissionStatusResponse:
    """Trả về trạng thái xử lý hiện tại của một submission (poll từ frontend)."""
    repo = SubmissionRepository(db)
    submission = repo.get(submission_id)
    return SubmissionStatusResponse(
        submission_id=submission.id,
        status=submission.status,
        updated_at=submission.updated_at,
        message=submission.status_message,
    )
