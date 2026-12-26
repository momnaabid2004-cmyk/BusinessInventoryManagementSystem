"""FastAPI application."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from app.api.middleware import RequestContextMiddleware
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import DomainError
from app.core.logging import configure_logging, request_id_var
from app.graph.assistant import Assistant
from app.graph.checkpointer import open_checkpointer
from app.mcp.client import MCPClient

log = logging.getLogger(__name__)


def _error(status: int, code: str, message: str, details=None) -> JSONResponse:
    error = {"code": code, "message": message, "request_id": request_id_var.get()}
    if details is not None:
        error["details"] = details
    return JSONResponse({"error": error}, status_code=status)


def _validation(_: Request, exc) -> JSONResponse:
    details = [{"field": ".".join(str(p) for p in e["loc"] if p not in ("body", "query", "path")),
                "message": e["msg"]} for e in exc.errors()]
    message = "; ".join(f"{d['field'] or 'request'}: {d['message']}" for d in details[:3])
    return _error(422, "validation_error", message, details)


def create_app(*, llm=None, mcp_client: MCPClient | None = None) -> FastAPI:
    """`llm` and `mcp_client` can be injected (tests)."""
    settings = get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        client = mcp_client or MCPClient()
        async with open_checkpointer() as checkpointer:
            app.state.assistant = Assistant(client, checkpointer, llm)
            try:
                yield
            finally:
                await client.close()

    production = settings.app_env == "production"
    app = FastAPI(title="Business Inventory & Sales Assistant", version="1.0.0", lifespan=lifespan,
                  docs_url=None if production else "/docs", redoc_url=None,
                  openapi_url=None if production else "/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH"],
                       allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Requested-With"])
    app.add_middleware(RequestContextMiddleware)

    app.add_exception_handler(DomainError, lambda _, e: _error(e.status, e.code, e.message, e.details))
    app.add_exception_handler(RequestValidationError, _validation)
    app.add_exception_handler(ValidationError, _validation)
    app.add_exception_handler(HTTPException, lambda _, e: _error(e.status_code, "http_error", str(e.detail)))

    @app.exception_handler(OperationalError)
    def database_error(_: Request, exc: OperationalError):
        log.error("database error", exc_info=exc)
        return _error(503, "database_unavailable", "The database is unavailable, please try again")

    @app.exception_handler(OverflowError)
    def number_too_large(_: Request, exc: OverflowError):
        return _error(422, "validation_error", "A number in the request is too large")

    @app.exception_handler(Exception)
    def unexpected(_: Request, exc: Exception):
        log.error("unhandled error", exc_info=exc)
        return _error(500, "internal_error", "Something went wrong")

    @app.get("/health", tags=["health"])
    def health():
        return {"status": "ok"}

    app.include_router(api_router)
    return app


app = create_app()
