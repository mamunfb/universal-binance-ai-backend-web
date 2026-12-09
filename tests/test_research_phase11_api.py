from fastapi.testclient import TestClient
import pytest
from app import main
from app.main import app

client = TestClient(app)

@pytest.fixture(autouse=True)
def disable_private_api_auth_for_unit_tests(monkeypatch):
    monkeypatch.setattr(main.settings, "app_env", "development")
    monkeypatch.setattr(main.settings, "personal_api_key", "")
    monkeypatch.setattr(main.settings, "ai_client_api_keys", "{}")

def test_phase_eleven_blocks_without_exchange_addresses(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    monkeypatch.setattr(main.settings, "evm_exchange_addresses", "")
    payload = client.get("/api/v1/research/phase-11").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["exchange_flow"] is None
    assert payload["candidate_selection_allowed"] is False

def test_phase_eleven_returns_only_bounded_labeled_flow(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    async def completed_phase_eight(**kwargs):
        return {"phase_status": "COMPLETED", "activity": {"exchange_flow": {"inflow_tokens": 10, "outflow_tokens": 4}}}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    monkeypatch.setattr(main, "research_phase_eight", completed_phase_eight)
    monkeypatch.setattr(main.settings, "evm_exchange_addresses", "binance=0x" + "1" * 40)
    payload = client.get("/api/v1/research/phase-11", params={"contract": "0x" + "2" * 40, "from_block": 1, "to_block": 2, "decimals": 18}).json()
    assert payload["phase_status"] == "COMPLETED"
    assert payload["exchange_flow"]["inflow_tokens"] == 10
    assert payload["exchange_address_count"] == 1
    assert payload["trading_enabled"] is False
