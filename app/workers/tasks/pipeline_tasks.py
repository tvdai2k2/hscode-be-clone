"""
app/workers/tasks/pipeline_tasks.py
Task điều phối toàn bộ pipeline cho một submission:
  extraction (tầng 3) -> hybrid retrieval (tầng 4) -> rerank + generate (tầng 5)
  -> lưu kết quả (tầng 6) -> cập nhật trạng thái submission.
"""
from celery.exceptions import SoftTimeLimitExceeded
from loguru import logger

from app.data.db.repositories.submission_repository import SubmissionRepository
from app.dependencies import SessionLocal
from app.extraction.normalizer.profile_builder import ProfileBuilder
from app.ranking.orchestrator import SuggestionOrchestrator
from app.retrieval.hybrid_search import HybridRetriever
from app.retrieval.keyword_search.opensearch_client import OpenSearchKeywordClient
from app.retrieval.vector_search.qdrant_client import QdrantSearchClient
from app.workers.celery_app import celery_app


class RetrievalStoreNotReady(Exception):
    """Kho dữ liệu tìm kiếm chưa được nạp - retry không giúp gì, phải chạy job index."""


def _assert_retrieval_stores_ready() -> None:
    """
    Kiểm tra trước khi tìm ứng viên. Nếu thiếu collection/index thì báo lỗi rõ ràng
    ngay, thay vì để Qdrant trả 404 giữa pipeline rồi retry vô ích.
    """
    if not QdrantSearchClient().collection_exists():
        raise RetrievalStoreNotReady(
            "Collection Qdrant chưa tồn tại. Chạy: "
            "python -m app.data.vectorstore.tariff_loader --json-dir <thư mục JSON>"
        )
    if not OpenSearchKeywordClient().index_exists():
        raise RetrievalStoreNotReady(
            "Index OpenSearch chưa tồn tại. Chạy: "
            "python -m app.data.vectorstore.tariff_loader --json-dir <thư mục JSON>"
        )


@celery_app.task(name="pipeline.run_suggestion", bind=True, max_retries=2)
def run_suggestion_pipeline(self, submission_id: str) -> None:
    """
    Entry point bất đồng bộ được gọi ngay sau khi POST /submissions.
    Chạy tuần tự toàn bộ pipeline và cập nhật status theo từng bước
    để frontend có thể poll qua GET /submissions/{id}/status.
    """
    db = SessionLocal()
    repo = SubmissionRepository(db)

    try:
        submission = repo.get(submission_id)
        repo.update_status(submission_id, status="extracting")

        # ---- Tầng 3: Bóc tách & chuẩn hóa ----
        builder = ProfileBuilder()
        profile = builder.build_from_submission(submission)

        # ---- Tầng 4: Tìm kiếm ứng viên (Hybrid: Semantic + BM25) ----
        repo.update_status(submission_id, status="searching")
        _assert_retrieval_stores_ready()
        retriever = HybridRetriever()
        candidates = retriever.search(profile, top_k=None)  # dùng CANDIDATE_TOP_K mặc định

        # ---- Tầng 5: Xếp hạng & sinh gợi ý ----
        repo.update_status(submission_id, status="ranking")
        orchestrator = SuggestionOrchestrator()
        result = orchestrator.rank_and_explain(profile, candidates)

        # ---- Lưu kết quả & đóng pipeline ----
        repo.save_result(submission_id, result_payload=result)
        repo.update_status(submission_id, status="done")
        logger.info(f"Submission {submission_id} hoàn tất pipeline.")

    except (RetrievalStoreNotReady, SoftTimeLimitExceeded) as exc:
        # Lỗi cấu hình/hết thời gian: retry chỉ làm status quay về 'searching'
        # khiến frontend tưởng đang chạy. Dừng hẳn ở trạng thái 'failed'.
        logger.error(f"Pipeline dừng cho submission {submission_id}: {exc}")
        repo.update_status(submission_id, status="failed", message=str(exc))

    except Exception as exc:  # noqa: BLE001
        logger.exception(f"Pipeline lỗi cho submission {submission_id}: {exc}")
        repo.update_status(submission_id, status="failed", message=str(exc))
        if self.request.retries >= self.max_retries:
            # Đã hết lượt retry -> giữ nguyên 'failed', không raise thêm
            # để trạng thái cuối cùng mà frontend thấy là terminal.
            return
        raise self.retry(exc=exc, countdown=10)
    finally:
        db.close()
