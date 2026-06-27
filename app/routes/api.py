from typing import List

from fastapi import APIRouter, Depends, HTTPException

from app.redis_client import get_redis_client
from app.cache.cache_manager import (
  get_cached_provider_status,
  get_popular_providers,
  get_provider_metrics,
  call_with_circuit_breaker,
  reset_circuit,
)
from app.schemas.schemas import ProviderStatus, ProviderMetrics, PopularProvider, PaymentResult

router = APIRouter()


def get_redis():
  return get_redis_client()


@router.get("/health")
async def health(redis=Depends(get_redis)):
  try:
    redis.ping()
  except Exception as exc:  # noqa: B902
    raise HTTPException(status_code=500, detail="Redis not available") from exc
  return {"status": "ok"}


@router.get("/providers/{provider_id}/status", response_model=ProviderStatus)
async def provider_status(provider_id: str, redis=Depends(get_redis)):
  status = get_cached_provider_status(redis, provider_id)
  return status


@router.get("/providers/{provider_id}/metrics", response_model=ProviderMetrics)
async def provider_metrics(provider_id: str, redis=Depends(get_redis)):
  metrics = get_provider_metrics(redis, provider_id)
  return metrics


@router.get("/providers/{provider_id}/simulate-payment", response_model=PaymentResult)
async def simulate_payment(provider_id: str, amount: float, redis=Depends(get_redis)):
  result = call_with_circuit_breaker(redis, provider_id, amount)
  return result


@router.get("/providers/popular", response_model=List[PopularProvider])
async def popular_providers(redis=Depends(get_redis)):
  providers = get_popular_providers(redis)
  return providers


@router.post("/admin/circuit/reset/{provider_id}")
async def admin_reset_circuit(provider_id: str, redis=Depends(get_redis)):
  reset_circuit(redis, provider_id)
  return {"provider_id": provider_id, "reset": True}
