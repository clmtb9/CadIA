import pytest
from fastapi.testclient import TestClient
from cadia_api.main import app

client = TestClient(app)

def test_phase4_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["phase"] == "Phase 4"

def test_phase4_authentication_and_isolation():
    # Test without auth token (defaults to user_default)
    response = client.post(
        "/api/chat",
        json={"message": "Crée une poutre de 8 mètres, section 200 × 400"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "create_beam"

    # Test with valid token for user_alpha
    response_alpha = client.post(
        "/api/chat",
        json={"message": "Crée une poutre de 5 mètres, section 150 × 300"},
        headers={"Authorization": "Bearer token-user-1"}
    )
    assert response_alpha.status_code == 200

    # Test with invalid token
    response_invalid = client.post(
        "/api/chat",
        json={"message": "Crée une poutre de 5 mètres, section 150 × 300"},
        headers={"Authorization": "Bearer invalid-token-xyz"}
    )
    assert response_invalid.status_code == 401
