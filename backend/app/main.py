from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.responses import build_meta
from app.api.v1.router import router as api_v1_router
from app.config import settings
from app.core.errors import ApiError
from app.database.init_db import check_database_connection, initialize_database
from app.schemas.common import ApiErrorEnvelope, ApiErrorBody


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    initialize_database()
    yield


app = FastAPI(
    title="Shramik AI",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(api_v1_router, prefix="/api/v1")


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, error: ApiError) -> JSONResponse:
    body = ApiErrorEnvelope(
        error=ApiErrorBody(
            code=error.code,
            message=error.message,
            details=error.details,
        ),
        meta=build_meta(request),
    )
    return JSONResponse(
        status_code=error.status_code,
        content=body.model_dump(mode="json", by_alias=True, exclude_none=True),
    )


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(
    request: Request,
    error: RequestValidationError,
) -> JSONResponse:
    from app.schemas.common import ApiErrorDetail

    details = [
        ApiErrorDetail(
            field=".".join(str(part) for part in item["loc"] if part not in {"body", "query", "path"})
            or "request",
            reason=item["msg"],
        )
        for item in error.errors()
    ]
    body = ApiErrorEnvelope(
        error=ApiErrorBody(
            code="VALIDATION_ERROR",
            message="One or more fields are invalid.",
            details=details,
        ),
        meta=build_meta(request),
    )
    return JSONResponse(
        status_code=422,
        content=body.model_dump(mode="json", by_alias=True, exclude_none=True),
    )


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(request: Request, _error: SQLAlchemyError) -> JSONResponse:
    body = ApiErrorEnvelope(
        error=ApiErrorBody(
            code="DEPENDENCY_UNAVAILABLE",
            message="The database is temporarily unavailable.",
        ),
        meta=build_meta(request),
    )
    return JSONResponse(
        status_code=503,
        content=body.model_dump(mode="json", by_alias=True, exclude_none=True),
    )


@app.get("/health")
def health() -> dict[str, str]:
    try:
        check_database_connection()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable",
        ) from error
    return {"status": "ok"}
