import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routes.api import router as api_router
from app.redis_client import get_redis_client
from app.cache.cache_manager import initialize_sample_data

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="Utkrusht Payment Circuit Breaker Service")


@app.on_event("startup")
async def startup_event() -> None:
  redis_client = get_redis_client()
  initialize_sample_data(redis_client)


@app.middleware("http")
async def log_requests(request: Request, call_next):
  response = await call_next(request)
  return response


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
  logger.error(f"Unhandled error: {exc}")
  return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(api_router, prefix="/api")
