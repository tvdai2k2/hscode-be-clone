"""
app/data/db/repositories/submission_repository.py
Repository pattern - tách logic truy xuất DB khỏi endpoint/task,
giúp dễ test và dễ thay đổi tầng lưu trữ sau này.
"""
from sqlalchemy.orm import Session

from app.data.db.models import Submission, SubmissionFeedback


class SubmissionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, description: str | None, input_types: list[str], file_ids: list[str]) -> Submission:
        submission = Submission(
            description=description,
            input_types=input_types,
            file_ids=file_ids,
            status="pending",
        )
        self.db.add(submission)
        self.db.commit()
        self.db.refresh(submission)
        return submission

    def get(self, submission_id: str) -> Submission | None:
        return self.db.get(Submission, submission_id)

    def update_status(self, submission_id: str, status: str, message: str | None = None) -> None:
        submission = self.get(submission_id)
        if submission is None:
            return
        submission.status = status
        submission.status_message = message
        self.db.commit()

    def save_result(self, submission_id: str, result_payload: dict) -> None:
        submission = self.get(submission_id)
        if submission is None:
            return
        submission.result_payload = result_payload
        self.db.commit()

    def record_feedback(
        self,
        submission_id: str,
        final_hs_code: str,
        was_suggestion_correct: bool,
        comment: str | None,
    ) -> SubmissionFeedback:
        feedback = SubmissionFeedback(
            submission_id=submission_id,
            final_hs_code=final_hs_code,
            was_suggestion_correct=was_suggestion_correct,
            comment=comment,
        )
        self.db.add(feedback)
        self.db.commit()
        self.db.refresh(feedback)
        return feedback
