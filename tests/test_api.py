"""
Unit tests for FastAPI REST API endpoints.
"""

from fastapi.testclient import TestClient
from icm_runtime.api.server import app

client = TestClient(app)


def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_api_workspace():
    res = client.get("/api/workspace")
    assert res.status_code == 200
    data = res.json()
    assert "name" in data
    assert "stages" in data
    assert len(data["stages"]) >= 3


def test_api_run():
    res = client.post("/api/run", json={"objective": "Test run", "mode": "AUTONOMOUS", "enable_cache": False})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] in ("SUCCESS", "FAILED")
    assert data["total_tokens_used"] > 0
