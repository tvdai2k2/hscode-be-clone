"""
app/api/v1/endpoints/health.py
GET /health - kiểm tra tình trạng hoạt động của service.
"""
from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health_check() -> dict:
    """Health check đơn giản cho load balancer / k8s readiness probe."""
    return {"status": "ok"}
