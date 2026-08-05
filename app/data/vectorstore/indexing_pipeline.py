"""
app/data/vectorstore/indexing_pipeline.py
Pipeline nạp/đồng bộ dữ liệu vào Qdrant:
1) Index toàn bộ dữ liệu HS Code quốc gia (batch job, chạy 1 lần / định kỳ)
2) Đồng bộ từng bản ghi feedback đã xác nhận vào 'lịch sử phê duyệt Bee Logistics'
   (chạy theo sự kiện, gọi từ notify_tasks.notify_feedback_recorded)
"""
import uuid

from qdrant_client.models import PointStruct
from sqlalchemy.orm import Session

from app.dependencies import SessionLocal
from app.data.db.models import Submission, SubmissionFeedback
from app.retrieval.embedding.bge_m3_client import BGEM3EmbeddingClient
from app.retrieval.vector_search.qdrant_client import QdrantSearchClient


def index_national_tariff(records: list[dict]) -> None:
    """
    Index toàn bộ biểu thuế / HS Code quốc gia vào Qdrant.
    records: list các dict {'hs_code': str, 'description': str}.
    Dùng cho GĐ 1 (Chuẩn bị dữ liệu & nền tảng) - chạy như một batch job riêng.
    """
    embedder = BGEM3EmbeddingClient()
    qdrant = QdrantSearchClient()
    qdrant.ensure_collection()

    descriptions = [r["description"] for r in records]
    vectors = embedder.embed(descriptions)

    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=vector,
            payload={
                "hs_code": record["hs_code"],
                "description": record["description"],
                "source": "national_tariff",
            },
        )
        for record, vector in zip(records, vectors)
    ]
    qdrant.upsert(points)


def index_feedback_record(submission_id: str) -> None:
    """
    Sau khi nhân sự xác nhận mã HS Code cuối cùng (feedback), đồng bộ bản ghi
    này vào Qdrant với source='bee_logistics_history' để làm giàu nguồn tri thức
    thực tiễn cho các lần tìm kiếm sau.
    """
    db: Session = SessionLocal()
    try:
        submission = db.get(Submission, submission_id)
        feedback = (
            db.query(SubmissionFeedback)
            .filter(SubmissionFeedback.submission_id == submission_id)
            .order_by(SubmissionFeedback.created_at.desc())
            .first()
        )
        if submission is None or feedback is None:
            return

        embedder = BGEM3EmbeddingClient()
        qdrant = QdrantSearchClient()
        qdrant.ensure_collection()

        vector = embedder.embed_one(submission.description or "")
        point = PointStruct(
            id=str(uuid.uuid4()),
            vector=vector,
            payload={
                "hs_code": feedback.final_hs_code,
                "description": submission.description or "",
                "source": "bee_logistics_history",
            },
        )
        qdrant.upsert([point])
    finally:
        db.close()
