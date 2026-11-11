from src.web_app import app
from fastapi.testclient import TestClient

client = TestClient(app)
response = client.get("/api/health")
print(response.json())
