"""Phase 1 smoke tests for health and demo sample endpoints."""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "truthgraph-backend"
    assert "gemini_configured" in data
    assert data["database_ready"] is True


def test_demo_sample_endpoint():
    response = client.get("/api/demo/sample")
    assert response.status_code == 200
    data = response.json()
    assert data["investigation_id"] == "demo-mcgc-2026-041"
    assert data["is_demo"] is True
    assert data["overall_verdict"] == "Contradicted"
    assert len(data["claims"]) >= 4
    assert len(data["graph"]["nodes"]) >= 6
    assert len(data["graph"]["edges"]) >= 6
