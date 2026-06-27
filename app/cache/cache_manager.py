import json
import time
import random
from typing import Any, Dict, List

from redis import Redis

from app.schemas.schemas import ProviderStatus, ProviderMetrics, PopularProvider, PaymentResult


def initialize_sample_data(redis_client: Redis) -> None:
  providers = ["provider-1", "provider-2", "provider-3"]
  now = int(time.time())

  for provider_id in providers:
    for i in range(5):
      key = f"provider_status:{provider_id}:{now - i}"
      value = json.dumps(
        {
          "provider_id": provider_id,
          "status": "healthy",
          "last_checked": now - i,
        }
      )
      redis_client.set(key, value, ex=60)

    redis_client.set(f"circuit:{provider_id}:state", "closed")
    redis_client.set(f"circuit:{provider_id}:failures", "0")
    redis_client.set(f"circuit:{provider_id}:last_failure", str(now - 120))

    redis_client.set(f"provider_metrics:{provider_id}:successes", "10")
    redis_client.set(f"provider_metrics:{provider_id}:failures", "2")
    redis_client.set(f"provider_metrics:{provider_id}:timeouts", "1")


def _simulate_external_status_fetch(provider_id: str) -> Dict[str, Any]:
  time.sleep(0.2)
  return {
    "provider_id": provider_id,
    "status": "healthy",
    "last_checked": int(time.time()),
  }


def _simulate_external_payment(provider_id: str, amount: float) -> Dict[str, Any]:
  time.sleep(0.2)
  if random.random() < 0.3:
    raise RuntimeError("Simulated payment failure")
  return {
    "provider_id": provider_id,
    "amount": amount,
    "status": "approved",
  }


def get_cached_provider_status(redis_client: Redis, provider_id: str) -> ProviderStatus:
  timestamp = int(time.time())
  key = f"provider_status:{provider_id}:{timestamp}"
  raw = redis_client.get(key)

  if raw is None:
    data = _simulate_external_status_fetch(provider_id)
    redis_client.set(key, json.dumps(data), ex=1)
  else:
    data = json.loads(raw)

  return ProviderStatus(
    provider_id=data["provider_id"],
    status=data["status"],
    last_checked=data["last_checked"],
  )


def get_popular_providers(redis_client: Redis) -> List[PopularProvider]:
  keys = redis_client.keys("provider_status:*")
  counts: Dict[str, int] = {}

  for key in keys:
    raw = redis_client.get(key)
    if not raw:
      continue
    try:
      data = json.loads(raw)
    except json.JSONDecodeError:
      continue
    provider_id = data.get("provider_id")
    counts[provider_id] = counts.get(provider_id, 0) + 1

  providers: List[PopularProvider] = []
  for provider_id, count in counts.items():
    providers.append(PopularProvider(provider_id=provider_id, recent_checks=count))

  providers.sort(key=lambda p: p.recent_checks, reverse=True)
  return providers


def get_provider_metrics(redis_client: Redis, provider_id: str) -> ProviderMetrics:
  successes_key = f"provider_metrics:{provider_id}:successes"
  failures_key = f"provider_metrics:{provider_id}:failures"
  timeouts_key = f"provider_metrics:{provider_id}:timeouts"

  successes_raw = redis_client.get(successes_key)
  failures_raw = redis_client.get(failures_key)
  timeouts_raw = redis_client.get(timeouts_key)

  successes = int(successes_raw) if successes_raw is not None else 0
  failures = int(failures_raw) if failures_raw is not None else 0
  timeouts = int(timeouts_raw) if timeouts_raw is not None else 0

  return ProviderMetrics(
    provider_id=provider_id,
    successes=successes,
    failures=failures,
    timeouts=timeouts,
  )


def record_payment_result(redis_client: Redis, provider_id: str, status: str) -> None:
  if status == "approved":
    key = f"provider_metrics:{provider_id}:successes"
    redis_client.incr(key)
  elif status == "failed":
    key = f"provider_metrics:{provider_id}:failures"
    redis_client.incr(key)
  elif status == "timeout":
    key = f"provider_metrics:{provider_id}:timeouts"
    redis_client.incr(key)


def _get_circuit_state(redis_client: Redis, provider_id: str) -> str:
  state_key = f"circuit:{provider_id}:state"
  state = redis_client.get(state_key)
  if state is None:
    state = "closed"
    redis_client.set(state_key, state)
  return state


def _get_failure_count(redis_client: Redis, provider_id: str) -> int:
  key = f"circuit:{provider_id}:failures"
  raw = redis_client.get(key)
  if raw is None:
    redis_client.set(key, "0")
    return 0
  return int(raw)


def _get_last_failure_ts(redis_client: Redis, provider_id: str) -> int:
  key = f"circuit:{provider_id}:last_failure"
  raw = redis_client.get(key)
  if raw is None:
    now = int(time.time())
    redis_client.set(key, str(now))
    return now
  return int(raw)


def _set_circuit_state(redis_client: Redis, provider_id: str, state: str) -> None:
  key = f"circuit:{provider_id}:state"
  redis_client.set(key, state)


def _set_failure_count(redis_client: Redis, provider_id: str, count: int) -> None:
  key = f"circuit:{provider_id}:failures"
  redis_client.set(key, str(count))


def _set_last_failure_ts(redis_client: Redis, provider_id: str, ts: int) -> None:
  key = f"circuit:{provider_id}:last_failure"
  redis_client.set(key, str(ts))


def reset_circuit(redis_client: Redis, provider_id: str) -> None:
  _set_circuit_state(redis_client, provider_id, "closed")
  _set_failure_count(redis_client, provider_id, 0)
  _set_last_failure_ts(redis_client, provider_id, int(time.time()))


def call_with_circuit_breaker(
  redis_client: Redis,
  provider_id: str,
  amount: float,
) -> PaymentResult:
  state = _get_circuit_state(redis_client, provider_id)
  failures = _get_failure_count(redis_client, provider_id)
  last_failure = _get_last_failure_ts(redis_client, provider_id)

  now = int(time.time())

  if state == "open":
    if now - last_failure < 30:
      return PaymentResult(
        provider_id=provider_id,
        amount=amount,
        status="circuit_open",
        circuit_open=True,
      )
    else:
      _set_circuit_state(redis_client, provider_id, "half-open")
      state = "half-open"

  try:
    result = _simulate_external_payment(provider_id, amount)
  except RuntimeError:
    failures += 1
    _set_failure_count(redis_client, provider_id, failures)
    _set_last_failure_ts(redis_client, provider_id, now)

    if failures >= 5 and now - last_failure <= 60:
      _set_circuit_state(redis_client, provider_id, "open")

    record_payment_result(redis_client, provider_id, "failed")

    return PaymentResult(
      provider_id=provider_id,
      amount=amount,
      status="failed",
      circuit_open=_get_circuit_state(redis_client, provider_id) == "open",
    )

  _set_failure_count(redis_client, provider_id, 0)
  _set_circuit_state(redis_client, provider_id, "closed")
  _set_last_failure_ts(redis_client, provider_id, now)

  record_payment_result(redis_client, provider_id, "approved")

  return PaymentResult(
    provider_id=result["provider_id"],
    amount=result["amount"],
    status=result["status"],
    circuit_open=False,
  )
