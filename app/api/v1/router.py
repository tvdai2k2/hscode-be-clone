"""
app/api/v1/router.py
Tổng hợp toàn bộ router con của API v1.
"""
from fastapi import APIRouter

from app.api.v1.endpoints import feedback, health, submissions, suggestions

api_router = APIRouter()

api_router.include_router(health.router, tags=["health"])
api_router.include_router(submissions.router, prefix="/submissions", tags=["submissions"])
api_router.include_router(suggestions.router, prefix="/suggestions", tags=["suggestions"])
api_router.include_router(feedback.router, prefix="/feedback", tags=["feedback"])
