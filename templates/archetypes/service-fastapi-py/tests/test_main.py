from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_service_info():
    response = client.get("/api/info")
    assert response.status_code == 200
    data = response.json()
    assert data["archetype"] == "service-fastapi-py"
