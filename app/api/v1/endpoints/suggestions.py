"""
app/api/v1/endpoints/suggestions.py
GET /suggestions/{id} - lấy kết quả Top-5 mã HS Code đã được gợi ý cho submission.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas.suggestion import HSCodeSuggestion, SuggestionResponse
from app.data.db.repositories.submission_repository import SubmissionRepository
from app.dependencies import get_db

router = APIRouter()


@router.get("/{submission_id}", response_model=SuggestionResponse)
def get_suggestions(
    submission_id: str,
    db: Session = Depends(get_db),
) -> SuggestionResponse:
    """
    Trả về Top-5 mã HS Code kèm độ tin cậy, lý do và căn cứ tham chiếu
    cho một submission đã xử lý xong (status = DONE).
    """
    repo = SubmissionRepository(db)
    submission = repo.get(submission_id)

    if submission is None:
        raise HTTPException(status_code=404, detail="Submission không tồn tại")
    if submission.status != "done":
        raise HTTPException(
            status_code=409,
            detail=f"Submission chưa xử lý xong (status hiện tại: {submission.status})",
        )

    suggestions = [
        HSCodeSuggestion(**item) for item in (submission.result_payload or {}).get("suggestions", [])
    ]

    return SuggestionResponse(
        submission_id=submission.id,
        suggestions=suggestions,
        candidate_count=(submission.result_payload or {}).get("candidate_count", 0),
    )
