"""API smoke tests run without an external server."""
from fastapi.testclient import TestClient
from backend.api_server import app

client = TestClient(app)

def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_docs():
    assert client.get("/api/docs").status_code == 200

def test_openapi():
    schema = client.get("/openapi.json").json()
    assert all(path in schema["paths"] for path in [
        "/api/process-csv", "/api/estimate-scenario", "/api/estimate-statistical", "/api/analyze-lifecycle"])
