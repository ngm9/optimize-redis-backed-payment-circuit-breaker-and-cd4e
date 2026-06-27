from typing import Dict


class InMemoryProviderStore:
  providers: Dict[str, Dict] = {
    "provider-1": {"name": "Provider One"},
    "provider-2": {"name": "Provider Two"},
    "provider-3": {"name": "Provider Three"},
  }

  @classmethod
  def get_provider(cls, provider_id: str) -> Dict:
    return cls.providers.get(provider_id, {"name": provider_id})
