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

def test_phase_eight_blocks_without_evm_provider(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    monkeypatch.setattr(main.settings, "evm_rpc_url", "")
    payload = client.get("/api/v1/research/phase-8").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["activity"] is None
    assert payload["candidate_selection_allowed"] is False

def test_phase_eight_keeps_bounded_transfer_evidence_honest(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    async def fake_activity(*args, **kwargs):
        return {"status": "COMPLETED", "transfer_count": 3, "whale_candidate_count": 1}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    monkeypatch.setattr(main.settings, "evm_rpc_url", "https://example.invalid/rpc")
    monkeypatch.setattr(main, "analyze_erc20_activity", fake_activity)
    monkeypatch.setattr(main, "get_evm_provider", lambda: object())
    payload = client.get("/api/v1/research/phase-8", params={
        "contract": "0x" + "1" * 40, "from_block": 100, "to_block": 110, "decimals": 18,
    }).json()
    assert payload["phase_status"] == "COMPLETED"
    assert payload["activity"]["transfer_count"] == 3
    assert payload["trading_enabled"] is False
    assert payload["probability_status"] == "NOT_ESTABLISHED"
