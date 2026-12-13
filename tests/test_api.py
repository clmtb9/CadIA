from fastapi.testclient import TestClient
from cadia_api.main import app, engine, fake_cw

client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "phase": "squelette de démonstration"}


def test_chat_endpoint_beam_request():
    response = client.post("/api/chat", json={"message": "Crée une poutre de 8 mètres, section 200 × 400"})
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "create_beam"
    assert data["proposed_plan"] is not None
    assert data["proposed_plan"]["width"] == 200.0
    assert data["proposed_plan"]["height"] == 400.0


def test_execute_plan_via_api():
    # Reset engine and fake_cw state or use unique coordinates
    payload = {
        "schema_version": "2.0.0",
        "width": 150.0,
        "height": 300.0,
        "p1": {"x": 10000.0, "y": 0.0, "z": 0.0},
        "p2": {"x": 16000.0, "y": 0.0, "z": 0.0},
        "p3": {"x": 10000.0, "y": 150.0, "z": 0.0},
        "material": "C24",
        "color_id": 5
    }
    response = client.post("/api/execute", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "executed"
    assert data["execution_mode"] == "SIMULATION"
    assert "element_id" in data
    assert "cadwork_guid" in data
    assert fake_cw.elements[data["element_id"]]["color_id"] == 5


def test_validate_then_execute_same_plan_does_not_create_false_collision():
    payload = {
        "schema_version": "2.0.0",
        "width": 150.0,
        "height": 300.0,
        "p1": {"x": 20000.0, "y": 0.0, "z": 0.0},
        "p2": {"x": 26000.0, "y": 0.0, "z": 0.0},
        "p3": {"x": 20000.0, "y": 150.0, "z": 0.0},
        "material": "C24",
        "color_id": 5
    }
    initial_box_count = len(engine.existing_boxes)

    validation = client.post("/api/plan/validate", json=payload)
    assert validation.status_code == 200
    assert len(engine.existing_boxes) == initial_box_count

    execution = client.post("/api/execute", json=payload)
    assert execution.status_code == 200
    assert execution.json()["execution_mode"] == "SIMULATION"
    assert len(engine.existing_boxes) == initial_box_count + 1


def test_invalid_beam_is_rejected_before_simulation():
    initial_count = len(fake_cw.elements)
    response = client.post("/api/execute", json={
        "width": 0, "height": 200,
        "p1": {}, "p2": {"x": 1000}, "p3": {"z": 1},
    })
    assert response.status_code == 422
    assert len(fake_cw.elements) == initial_count


def test_old_rgb_contract_is_rejected_without_simulated_creation():
    initial_count = len(fake_cw.elements)
    response = client.post("/api/execute", json={
        "width": 100, "height": 200, "p1": {}, "p2": {"x": 1000}, "p3": {"z": 1},
        "color_rgb": [120, 140, 160],
    })
    assert response.status_code == 422
    assert len(fake_cw.elements) == initial_count


def test_short_beam_warning_is_returned_on_validation_and_simulated_execution():
    payload = {
        "width": 200, "height": 400,
        "p1": {"x": 50000}, "p2": {"x": 50001}, "p3": {"x": 50000, "z": 1},
    }
    validation = client.post("/api/plan/validate", json=payload)
    assert validation.status_code == 200
    assert validation.json()["engine_result"]["warnings"][0]["code"] == "W_SECTION_EXCEEDS_LENGTH"
    execution = client.post("/api/execute", json=payload)
    assert execution.status_code == 200
    assert execution.json()["execution_mode"] == "SIMULATION"
    assert execution.json()["warnings"][0]["code"] == "W_SECTION_EXCEEDS_LENGTH"
