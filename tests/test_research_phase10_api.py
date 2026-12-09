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

def test_phase_ten_blocks_without_verified_smart_money_configuration(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    monkeypatch.setattr(main.settings, "evm_chain_rpc_urls", "[]")
    monkeypatch.setattr(main.settings, "evm_chain_token_contracts", "[]")
    monkeypatch.setattr(main.settings, "evm_wallet_registry", "[]")
    payload = client.get("/api/v1/research/phase-10").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["smart_money"] is None
    assert payload["candidate_selection_allowed"] is False
    assert payload["probability_status"] == "NOT_ESTABLISHED"

def test_phase_ten_does_not_overclaim_unconfigured_asset_range(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    monkeypatch.setattr(main.settings, "evm_chain_rpc_urls", '[{"chain_id":1,"chain_name":"Ethereum","rpc_url":"https://example.invalid"}]')
    monkeypatch.setattr(main.settings, "evm_chain_token_contracts", '[{"asset_id":"demo","chain_id":1,"chain_name":"Ethereum","contract_address":"0x' + '1'*40 + '"}]')
    monkeypatch.setattr(main.settings, "evm_wallet_registry", '[{"chain_id":1,"wallets":[]}]')
    payload = client.get("/api/v1/research/phase-10").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["smart_money"] is None
    assert payload["trading_enabled"] is False
