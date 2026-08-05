"""
app/workers/tasks/notify_tasks.py
Tác vụ nền cho thông báo & đồng bộ dữ liệu phụ trợ, ví dụ:
- Đồng bộ feedback đã xác nhận vào kho lịch sử phê duyệt (re-index Qdrant/OpenSearch)
- Gửi thông báo (email/webhook) khi submission hoàn tất hoặc thất bại
"""
from loguru import logger

from app.workers.celery_app import celery_app


@celery_app.task(name="notify.feedback_recorded")
def notify_feedback_recorded(submission_id: str) -> None:
    """
    Khi nhân sự xác nhận mã HS Code cuối cùng, đẩy job re-index bản ghi này
    vào 'lịch sử phê duyệt Bee Logistics' để làm giàu nguồn tri thức retrieval.
    """
    from app.data.vectorstore.indexing_pipeline import index_feedback_record

    logger.info(f"Đồng bộ feedback cho submission {submission_id} vào vector store")
    index_feedback_record(submission_id)


@celery_app.task(name="notify.submission_done")
def notify_submission_done(submission_id: str) -> None:
    """Thông báo (email/webhook) tới người dùng khi có kết quả Top-5."""
    logger.info(f"Submission {submission_id} đã có kết quả gợi ý.")
    # TODO: tích hợp kênh thông báo thực tế (email/webhook/websocket)
