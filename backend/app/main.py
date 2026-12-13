from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.auth import router as auth_router
from app.api.routes.bookings import router as bookings_router
from app.api.routes.events import router as events_router
from app.api.routes.payments import router as payments_router
from app.core.config import settings
from app.core.exceptions import AppError


def create_app() -> FastAPI:
    """Application factory creating the FastAPI instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(AppError)
    def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @application.get("/api/health", tags=["health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "currency": settings.DEFAULT_CURRENCY}

    application.include_router(auth_router)
    application.include_router(events_router)
    application.include_router(bookings_router)
    application.include_router(payments_router)

    return application


app = create_app()
