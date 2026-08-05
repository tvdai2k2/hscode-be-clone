"""
app/workers/celery_app.py
Khởi tạo Celery app dùng Redis làm broker & result backend.
Các tác vụ nặng (OCR, CV, embedding, rerank, LLM) chạy ở đây để
tránh nghẽn tầng API.
"""
from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "hs_code_backend",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks.extraction_tasks",
        "app.workers.tasks.pipeline_tasks",
        "app.workers.tasks.notify_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Ho_Chi_Minh",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,  # tác vụ nặng (OCR/LLM) -> tránh 1 worker ôm nhiều job
    # Chặn trường hợp một task treo (Qdrant/OpenSearch/LLM không phản hồi) giữ
    # worker slot vô hạn. Soft limit raise SoftTimeLimitExceeded để task kịp
    # cập nhật status='failed' trước khi hard limit kill hẳn process.
    task_soft_time_limit=settings.CELERY_TASK_SOFT_TIME_LIMIT,
    task_time_limit=settings.CELERY_TASK_TIME_LIMIT,
)
