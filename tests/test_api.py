from copy import deepcopy
import json

import pytest
from fastapi.testclient import TestClient

import cadia_api.main as api
from cadia_engine.engine import CadIAEngine
from cadia_api.main import app, engine, fake_cw
from fake_cadwork.adapter import FakeCadwork
from cadia_core.core import CadIACore
from cadia_core.provider import DeterministicProvider
from cadia_api.storage import AIUsage, PlanRecord, SessionLocal

client = TestClient(app)


@pytest.fixture(autouse=True)
def deterministic_core_for_api_tests(monkeypatch):
    engine.existing_boxes = []
    fake_cw.elements = {}
    fake_cw._next_id = 1
    fake_cw.execution_log = []
    cleanup = SessionLocal()
    cleanup.query(AIUsage).filter(AIUsage.user_id == "user_default").delete()
    cleanup.commit()
    cleanup.close()
    monkeypatch.setattr(
        api,
        "cadia_core",
        CadIACore(provider=DeterministicProvider(), engine=engine),
    )


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "phase": "phase 4 - comptes et durcissement", "execution_mode": "SIMULATION"}


def test_project_and_conversation_persistence():
    project = client.post("/api/projects", json={"name": "Test projet", "units": "mm"})
    assert project.status_code == 200
    project_id = project.json()["id"]
    conversation = client.post(
        f"/api/projects/{project_id}/conversations",
        json={"title": "Poutres"},
    )
    assert conversation.status_code == 200
    assert conversation.json()["project_id"] == project_id

    projects = client.get("/api/projects")
    assert projects.status_code == 200
    assert any(item["id"] == project_id for item in projects.json())


def test_plan_modify_approve_and_conversation_persistence():
    project = client.post("/api/projects", json={"name": "Plan test", "units": "mm"})
    project_id = project.json()["id"]
    conversation = client.post(
        f"/api/projects/{project_id}/conversations",
        json={"title": "Conversation test"},
    )
    conversation_id = conversation.json()["id"]
    beam = {
        "width": 200,
        "height": 400,
        "p1": {"x": 0, "y": 0, "z": 0},
        "p2": {"x": 8000, "y": 0, "z": 0},
        "p3": {"x": 0, "y": 200, "z": 0},
        "material": "C24",
    }
    created = client.post("/api/plans", json={"project_id": project_id, "beam": beam})
    assert created.status_code == 200
    plan_id = created.json()["id"]
    original_hash = created.json()["plan_hash"]

    modified = client.put(f"/api/plans/{plan_id}", json={**beam, "width": 180})
    assert modified.status_code == 200
    assert modified.json()["plan_hash"] != original_hash

    approved = client.post(
        f"/api/plans/{plan_id}/approve",
        json={"approved_by": "Utilisateur local"},
    )
    assert approved.status_code == 200
    assert approved.json()["plan_status"] == "approved"

    added = client.post(
        f"/api/projects/{project_id}/conversations/{conversation_id}/messages",
        json={"role": "user", "content": "Crée une poutre"},
    )
    assert added.status_code == 200
    read = client.get(
        f"/api/projects/{project_id}/conversations/{conversation_id}/messages"
    )
    assert read.status_code == 200
    assert read.json()["messages"][0]["content"] == "Crée une poutre"


def test_approved_plan_hash_rejects_modification():
    project = client.post("/api/projects", json={"name": "Hash approval"}).json()
    beam = {
        "width": 200, "height": 400,
        "p1": {"x": 0, "y": 0, "z": 0},
        "p2": {"x": 8000, "y": 0, "z": 0},
        "p3": {"x": 0, "y": 200, "z": 0},
        "material": "C24",
    }
    plan = client.post("/api/plans", json={"project_id": project["id"], "beam": beam}).json()
    approved = client.post(
        f"/api/plans/{plan['id']}/approve",
        json={"approved_by": "Utilisateur test"},
    )
    assert approved.status_code == 200
    modified = client.put(
        f"/api/plans/{plan['id']}",
        json={**beam, "width": 180},
    )
    assert modified.status_code == 200
    executed = client.post(f"/api/plans/{plan['id']}/execute")
    assert executed.status_code == 409
    assert executed.json()["detail"]["error_code"] == "E_PLAN_HASH_MISMATCH"


def test_approved_plan_expires_and_replay_is_refused():
    project = client.post("/api/projects", json={"name": "Approval lifecycle"}).json()
    beam = {
        "width": 200, "height": 400,
        "p1": {"x": 100, "y": 0, "z": 0},
        "p2": {"x": 8100, "y": 0, "z": 0},
        "p3": {"x": 100, "y": 200, "z": 0},
        "material": "C24",
    }
    plan = client.post("/api/plans", json={"project_id": project["id"], "beam": beam}).json()
    approved = client.post(
        f"/api/plans/{plan['id']}/approve",
        json={"approved_by": "Utilisateur test"},
    )
    assert approved.status_code == 200
    executed = client.post(f"/api/plans/{plan['id']}/execute")
    assert executed.status_code == 200
    replay = client.post(f"/api/plans/{plan['id']}/execute")
    assert replay.status_code == 409
    assert replay.json()["detail"]["error_code"] == "E_PLAN_REPLAYED"

    expired_plan = client.post(
        "/api/plans",
        json={"project_id": project["id"], "beam": {
            **beam,
            "p1": {"x": 50000, "y": 0, "z": 0},
            "p2": {"x": 58000, "y": 0, "z": 0},
            "p3": {"x": 50000, "y": 200, "z": 0},
        }},
    ).json()
    approved_expired = client.post(
        f"/api/plans/{expired_plan['id']}/approve",
        json={"approved_by": "Utilisateur test"},
    )
    assert approved_expired.status_code == 200
    db = SessionLocal()
    record = db.query(PlanRecord).filter(PlanRecord.id == expired_plan["id"]).first()
    approval = json.loads(record.approval_json)
    approval["expires_at"] = "2000-01-01T00:00:00+00:00"
    record.approval_json = json.dumps(approval)
    db.commit()
    db.close()
    expired = client.post(f"/api/plans/{expired_plan['id']}/execute")
    assert expired.status_code == 410
    assert expired.json()["detail"]["error_code"] == "E_APPROVAL_EXPIRED"


def test_chat_endpoint_beam_request():
    response = client.post("/api/chat", json={"message": "Crée une poutre de 8 mètres, section 200 × 400"})
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "create_beam"
    assert data["proposed_plan"] is not None
    assert data["proposed_plan"]["width"] == 200.0
    assert data["proposed_plan"]["height"] == 400.0


def test_conversation_messages_are_isolated_and_persisted():
    project = client.post("/api/projects", json={"name": "Historique", "units": "mm"}).json()
    conversation = client.post(
        f"/api/projects/{project['id']}/conversations",
        json={"title": "Session persistante"},
    ).json()

    response = client.post("/api/chat", json={
        "message": "Crée une poutre de 8 mètres, section 200 × 400",
        "project_id": project["id"],
        "conversation_id": conversation["id"],
    })
    assert response.status_code == 200

    listed = client.get(f"/api/projects/{project['id']}/conversations")
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == conversation["id"]

    history = client.get(
        f"/api/projects/{project['id']}/conversations/{conversation['id']}/messages"
    )
    assert history.status_code == 200
    roles = [item["role"] for item in history.json()["messages"]]
    assert roles == ["user", "assistant"]

    other_user = client.post(
        f"/api/projects/{project['id']}/conversations/{conversation['id']}/messages",
        headers={"Authorization": "Bearer token-user-2"},
        json={"role": "user", "content": "Autre utilisateur"},
    )
    assert other_user.status_code == 404


def test_chat_stream_returns_status_delta_and_final():
    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"message": "Crée une poutre de 8 mètres, section 200 × 400"},
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = "".join(response.iter_text())
    assert "event: status" in body
    assert "event: delta" in body
    assert "event: final" in body
    assert '"intent": "create_beam"' in body
    assert '"plan_status": "validated"' in body


def test_quota_returns_usage_and_blocks_over_limit(monkeypatch):
    project_id = "quota-test-unique"
    headers = {"Authorization": "Bearer token-user-1"}
    cleanup = SessionLocal()
    cleanup.query(AIUsage).filter(AIUsage.user_id == "user_alpha").delete()
    cleanup.commit()
    cleanup.close()
    monkeypatch.setattr(api, "_quota_limits", lambda: {
        "requests": 1,
        "tokens": 100_000,
        "budget": 5.0,
        "rpm": 20,
        "input_rate": 0.10,
        "output_rate": 0.40,
    })
    first = client.post("/api/chat", json={
        "message": "Crée une poutre de 8 mètres, section 200 × 400",
        "project_id": project_id,
    }, headers=headers)
    assert first.status_code == 200

    quota = client.get("/api/quota", params={"project_id": project_id}, headers=headers)
    assert quota.status_code == 200
    assert quota.json()["requests"]["used"] >= 1

    second = client.post("/api/chat", json={
        "message": "Crée une poutre de 8 mètres, section 200 × 400",
        "project_id": project_id,
    }, headers=headers)
    assert second.status_code == 429
    assert second.json()["detail"]["error_code"] == "E_QUOTA_EXCEEDED"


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


@pytest.fixture
def isolated_simulation(monkeypatch):
    simulation_engine = CadIAEngine()
    simulation = FakeCadwork()
    monkeypatch.setattr(api, "engine", simulation_engine)
    monkeypatch.setattr(api, "fake_cw", simulation)
    return simulation_engine, simulation


def test_simulation_refusals_do_not_change_state(isolated_simulation, monkeypatch):
    simulation_engine, simulation = isolated_simulation
    executed_results = []
    execute_plan = simulation.execute_plan

    def record_execution(result):
        executed_results.append(result)
        return execute_plan(result)

    monkeypatch.setattr(simulation, "execute_plan", record_execution)
    beam = {"width": 100, "height": 200, "p1": {}, "p2": {"x": 1000}, "p3": {"z": 1}}
    validation = client.post("/api/plan/validate", json=beam)
    assert validation.status_code == 200
    assert simulation_engine.existing_boxes == []
    assert simulation.elements == {}
    assert executed_results == []
    created = client.post("/api/execute", json=beam)
    assert created.status_code == 200
    assert created.json()["execution_mode"] == "SIMULATION"
    assert len(executed_results) == 1
    executed_results.clear()
    initial_boxes = list(simulation_engine.existing_boxes)
    initial_elements = deepcopy(simulation.elements)
    initial_log = deepcopy(simulation.execution_log)

    overlapping = {**beam, "p1": {"x": 500}, "p2": {"x": 1500}, "p3": {"x": 500, "z": 1}}
    invalid = {**beam, "width": 0}
    for candidate, status_code in ((beam, 400), (overlapping, 400), (invalid, 422)):
        response = client.post("/api/execute", json=candidate)
        assert response.status_code == status_code
        assert simulation_engine.existing_boxes == initial_boxes
        assert simulation.elements == initial_elements
        assert simulation.execution_log == initial_log
        assert executed_results == []


def test_simulation_failure_before_creation_does_not_change_state(isolated_simulation, monkeypatch):
    simulation_engine, simulation = isolated_simulation

    def fail_before_creation(result):
        raise ValueError("Échec simulé avant création")

    monkeypatch.setattr(simulation, "execute_plan", fail_before_creation)
    with TestClient(app, raise_server_exceptions=False) as failing_client:
        response = failing_client.post("/api/execute", json={
            "width": 100, "height": 200, "p1": {}, "p2": {"x": 1000}, "p3": {"z": 1},
        })
    assert response.status_code == 500
    assert simulation_engine.existing_boxes == []
    assert simulation.elements == {}
    assert simulation.execution_log == []


@pytest.mark.parametrize(("failure_step", "failure_type"), [
    ("color", ValueError), ("color", TypeError), ("guid", ValueError),
])
def test_partial_simulation_failure_is_reported_without_recording(
    isolated_simulation, monkeypatch, failure_step, failure_type,
):
    simulation_engine, simulation = isolated_simulation
    initial = client.post("/api/execute", json={
        "width": 100, "height": 200,
        "p1": {"x": -3000}, "p2": {"x": -2000}, "p3": {"x": -3000, "z": 1},
    })
    assert initial.status_code == 200
    initial_boxes = list(simulation_engine.existing_boxes)
    initial_elements = deepcopy(simulation.elements)

    def fail_after_creation(*args):
        raise failure_type("Échec simulé après création")

    method = "set_color" if failure_step == "color" else "get_element_cadwork_guid"
    monkeypatch.setattr(simulation, method, fail_after_creation)
    with TestClient(app, raise_server_exceptions=False) as failing_client:
        response = failing_client.post("/api/execute", json={
            "width": 100, "height": 200, "p1": {}, "p2": {"x": 1000}, "p3": {"z": 1},
            "color_id": 5,
        })
    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["status"] == "result_unknown"
    assert detail["error_code"] == "E_SIMULATION_PARTIAL_EXECUTION"
    assert detail["execution_mode"] == "SIMULATION"
    assert detail["simulated_element_id"] in simulation.elements
    assert "ne pas relancer" in detail["message"]
    assert ("couleur" if failure_step == "color" else "GUID") in detail["message"]
    assert simulation_engine.existing_boxes == initial_boxes
    assert len(simulation.elements) == 2
    assert all(simulation.elements[eid] == element for eid, element in initial_elements.items())
    partial_element = simulation.elements[detail["simulated_element_id"]]
    assert partial_element["color_id"] == (None if failure_step == "color" else 5)
    assert simulation.execution_log[1]["function"] == "create_rectangular_beam_points"
    assert simulation.execution_log[1]["mode"] == "SIMULATION"
