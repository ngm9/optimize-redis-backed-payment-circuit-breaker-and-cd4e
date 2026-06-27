from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class ProviderStatus(BaseModel):
  provider_id: str
  status: str
  last_checked: int


class ProviderMetrics(BaseModel):
  provider_id: str
  successes: int
  failures: int
  timeouts: int


class PaymentResult(BaseModel):
  provider_id: str
  amount: float
  status: str
  circuit_open: bool = False


class PopularProvider(BaseModel):
  provider_id: str
  recent_checks: int


class ErrorResponse(BaseModel):
  detail: str
  timestamp: Optional[datetime] = None
