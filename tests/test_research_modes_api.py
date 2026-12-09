from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_research_modes_exposes_spot_and_futures_rules():
    response = client.get("/api/v1/research/modes")

    assert response.status_code == 200
    body = response.json()
    assert body["research_only"] is True
    assert body["trading_enabled"] is False
    assert body["default_timezone"] == "Asia/Dhaka"
    assert body["final_decisions"] == ["BUY", "WAIT", "NO TRADE"]
    assert len(body["phases"]) == 20
    assert body["phases"][0]["number"] == 1
    assert body["phases"][-1]["number"] == 20
    assert {mode["id"] for mode in body["modes"]} == {"spot", "futures"}


def test_research_modes_keeps_direction_rules_separate():
    modes = client.get("/api/v1/research/modes").json()["modes"]
    by_id = {mode["id"]: mode for mode in modes}

    assert by_id["spot"]["directions"] == ["LONG"]
    assert by_id["futures"]["directions"] == ["LONG", "SHORT"]
    assert "No leverage" in by_id["spot"]["risk_rules"][0]
    assert "funding" in by_id["futures"]["risk_rules"][0]
