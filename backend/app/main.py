import logging
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.api.routes import router
from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger("analyst.api")


def create_app() -> FastAPI:
    app = FastAPI(title="AI Data Analyst", version="0.3.0", description="第三阶段：有界 LangGraph 数据分析与可信报告。")
    app.add_middleware(
        CORSMiddleware, allow_origins=get_settings().cors_origins,
        allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
    )
    app.include_router(router)

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        start = perf_counter()
        response = await call_next(request)
        # Do not log question bodies, query parameters, credentials or SQL errors.
        logger.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code, (perf_counter() - start) * 1000)
        return response

    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message}})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"error": {"code": "VALIDATION_ERROR", "message": "请求参数不符合要求。", "fields": [".".join(map(str, error["loc"])) for error in exc.errors()]}})

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.warning("Database operation failed (%s)", type(exc).__name__)
        return JSONResponse(status_code=503, content={"error": {"code": "DATABASE_UNAVAILABLE", "message": "数据库暂不可用，请检查连接配置和数据库迁移。"}})

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": "HTTP_ERROR", "message": str(exc.detail)}})

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.error("Unexpected request failure (%s)", type(exc).__name__)
        return JSONResponse(status_code=500, content={"error": {"code": "INTERNAL_ERROR", "message": "服务暂时无法完成请求。"}})

    return app


app = create_app()
