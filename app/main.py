"""
app/main.py
FastAPI App initialization & router inclusion.
Điểm khởi chạy chính của backend Hệ thống Gợi ý HS Code.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.v1.router import api_router
from app.config import get_settings

settings = get_settings()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        description="API gợi ý mã HS Code cho hàng hóa thông quan (Bee Logistics / OpenFreightOne)",
        version="0.1.0",
        debug=settings.DEBUG,
    )

    # CORS - cho phép frontend (React/Next.js) gọi API
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # TODO: siết lại theo domain thật khi deploy
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Đăng ký toàn bộ router v1 (submissions, suggestions, feedback, health)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.on_event("startup")
    async def on_startup() -> None:
        logger.info(f"{settings.APP_NAME} starting up in '{settings.APP_ENV}' mode")

    @app.on_event("shutdown")
    async def on_shutdown() -> None:
        logger.info(f"{settings.APP_NAME} shutting down")

    return app


app = create_app()
