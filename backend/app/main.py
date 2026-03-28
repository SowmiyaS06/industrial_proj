import logging
import time

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request

from app.config import get_settings
from app.db.mongo import init_mongo
from app.routes.pdf_routes import router as pdf_router
from app.services.embedding_service import get_embedder
from app.services.pdf_service import ensure_storage_dirs


settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    ensure_storage_dirs()
    init_mongo()
    if settings.preload_embedding_model:
        get_embedder()


app.include_router(pdf_router)


@app.middleware("http")
async def request_logging_and_api_key(request: Request, call_next):
    if settings.api_key and request.url.path != "/health" and request.method != "OPTIONS":
        if request.headers.get("x-api-key", "") != settings.api_key:
            return JSONResponse(status_code=401, content={"error": "Unauthorized", "detail": "Invalid API key."})

    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    logging.getLogger("app.request").info(
        "%s %s -> %s (%.2fms)",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": "Validation error", "detail": exc.errors()},
    )


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok", "service": settings.app_name}
