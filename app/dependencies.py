"""
app/dependencies.py
DB Session & dependency injection cho FastAPI endpoints.
"""
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

settings = get_settings()

engine = create_engine(settings.POSTGRES_DSN, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """Cấp một DB session cho mỗi request, đóng lại sau khi xong."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_hybrid_search():
    """Dependency trả về instance HybridRetriever (tầng 4)."""
    from app.retrieval.hybrid_search import HybridRetriever

    return HybridRetriever()


def get_orchestrator():
    """Dependency trả về instance Orchestrator (tầng 5) điều phối rerank + generate."""
    from app.ranking.orchestrator import SuggestionOrchestrator

    return SuggestionOrchestrator()
