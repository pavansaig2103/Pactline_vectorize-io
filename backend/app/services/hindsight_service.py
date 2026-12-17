from hindsight_client import Hindsight
from ..config import settings

class HindsightService:
    def __init__(self):
        self.client = Hindsight(base_url=settings.HINDSIGHT_BASE_URL, api_key=settings.HINDSIGHT_API_KEY or None, timeout=30.0, max_attempts=3) if settings.HINDSIGHT_API_KEY else None

    def ensure_bank(self, bank_id: str, name: str):
        if not self.client:
            raise RuntimeError("HINDSIGHT_API_KEY is not configured")
        try:
            self.client.get_bank_config(bank_id)
            return {"created": False}
        except Exception:
            self.client.create_bank(bank_id=bank_id, name=name)
            return {"created": True}

    def retain(self, bank_id: str, content: str, timestamp=None, document_id=None):
        if not self.client:
            raise RuntimeError("HINDSIGHT_API_KEY is not configured")
        return self.client.retain(bank_id=bank_id, content=content, timestamp=timestamp, document_id=document_id, context="PACTLINE client interaction")

    def recall(self, bank_id: str, query: str):
        if not self.client:
            raise RuntimeError("HINDSIGHT_API_KEY is not configured")
        return self.client.recall(bank_id=bank_id, query=query, max_tokens=4096, budget="mid", include_source_facts=True)

    def reflect(self, bank_id: str, query: str):
        if not self.client:
            raise RuntimeError("HINDSIGHT_API_KEY is not configured")
        return self.client.reflect(bank_id=bank_id, query=query, budget="low", include_facts=True)

    def health(self):
        if not self.client:
            return {"configured": False, "status": "not_configured"}
        try:
            self.client.get_bank_config("pactline-healthcheck")
            return {"configured": True, "status": "connected"}
        except Exception:
            return {"configured": True, "status": "reachable_or_config_error"}
