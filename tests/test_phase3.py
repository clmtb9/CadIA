import json
import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

import cadia_api.main as api
from cadia_link import CadIALink
from cadia_api.storage import ExecutionRecord, SessionLocal


def test_link_pair_and_hello():
    link = CadIALink(api_base_url="http://127.0.0.1:8000")
    link._request = lambda method, path, payload=None, authenticated=False: (
        {"status": "paired", "link_token": "test-token", "device_id": "device-1"}
        if path == "/api/link/pair"
        else {
            "status": "connected",
            "accepted_protocol": "3.0.0",
            "accepted_capabilities": ["create_beam"],
        }
    )
    paired = link.pair("device-1")
    assert paired["status"] == "paired"
    assert link.paired is True
    hello = link.hello(cadwork_version="2025", embedded_python="3.12.7", capabilities=["create_beam"])
    assert hello["status"] == "connected"


def test_link_api_pairing_protocol():
    client = TestClient(api.app)
    pair = client.post("/api/link/pair", json={"device_id": "test-device"})
    assert pair.status_code == 200
    token = pair.json()["link_token"]
    hello = client.post(
        "/api/link/hello",
        headers={"X-CadIA-Link-Token": token},
        json={
            "protocol_version": "3.0.0",
            "link_version": "0.1.0",
            "cadwork_version": "2025",
            "embedded_python": "3.12.7",
            "device_id": "test-device",
            "capabilities": ["create_beam", "delete_elements"],
        },
    )
    assert hello.status_code == 200
    assert hello.json()["status"] == "connected"
    wrong_protocol = client.post(
        "/api/link/hello",
        headers={"X-CadIA-Link-Token": token},
        json={
            "protocol_version": "1.0.0",
            "link_version": "0.1.0",
            "cadwork_version": "2025",
            "embedded_python": "3.12.7",
            "device_id": "test-device",
            "capabilities": [],
        },
    )
    assert wrong_protocol.status_code == 409
    assert wrong_protocol.json()["detail"]["error_code"] == "E_PLUGIN_PROTOCOL_MISMATCH"


def _load_plugin():
    path = Path(__file__).resolve().parents[1] / "cadwork_plugin" / "src" / "plugin.py"
    spec = importlib.util.spec_from_file_location("cadia_plugin_phase3", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_plugin_rejects_unapproved_and_duplicate_commands():
    plugin = _load_plugin()
    base = {
        "protocol_version": "3.0.0",
        "action": "execute_plan",
        "idempotency_key": "plan-op",
        "plan": {"status": "draft", "approval": {"signature": "test"}},
        "creation_result": {"status": "success"},
    }
    unapproved = json.loads(plugin.process_command(json.dumps(base)))
    assert unapproved["error_code"] == "E_APPROVAL_INVALID"

    approved = dict(base)
    approved["plan"] = {"status": "approved", "approval": {"signature": "test"}}
    no_adapter = json.loads(plugin.process_command(json.dumps(approved)))
    assert no_adapter["error_code"] == "E_CADWORK_NOT_CONNECTED"

    class Adapter:
        def execute_plan(self, creation_result):
            return 123

        def get_element_cadwork_guid(self, element_id):
            return "guid-123"

    executed = json.loads(plugin.process_command(json.dumps(approved), adapter=Adapter(), executed_markers=[]))
    assert executed["status"] == "success"
    duplicate = json.loads(plugin.process_command(
        json.dumps(approved),
        adapter=Adapter(),
        executed_markers=["plan-op"],
    ))
    assert duplicate["error_code"] == "E_PLAN_REPLAYED"


def test_plugin_hello_reports_no_real_cadwork_access():
    plugin = _load_plugin()
    hello = json.loads(plugin.process_command(json.dumps({
        "protocol_version": "3.0.0",
        "action": "hello",
    })))
    assert hello["status"] == "ok"
    assert hello["execution_mode"] == "SIMULATION"
    assert "create_beam" in hello["capabilities"]


def test_batch_execution_is_persistent_and_idempotent():
    client = TestClient(api.app)
    project = client.post("/api/projects", json={"name": "Lot Phase 3"}).json()
    beam = {
        "width": 200,
        "height": 400,
        "p1": {"x": 70000, "y": 0, "z": 0},
        "p2": {"x": 78000, "y": 0, "z": 0},
        "p3": {"x": 70000, "y": 200, "z": 0},
        "material": "C24",
    }
    plan = client.post("/api/plans", json={
        "project_id": project["id"],
        "beam": beam,
    }).json()
    approved = client.post(
        f"/api/plans/{plan['id']}/approve",
        json={"approved_by": "Utilisateur test"},
    )
    assert approved.status_code == 200

    batch = client.post(f"/api/plans/{plan['id']}/batch")
    assert batch.status_code == 200
    assert batch.json()["status"] == "succeeded"
    execution_id = batch.json()["execution_id"]

    replay = client.post(f"/api/plans/{plan['id']}/batch")
    assert replay.status_code == 409
    assert replay.json()["detail"]["error_code"] == "E_PLAN_REPLAYED"

    reconcile = client.post(f"/api/executions/{execution_id}/reconcile")
    assert reconcile.status_code == 200
    assert reconcile.json()["status"] == "succeeded"
    assert reconcile.json()["cadwork_ids"]


def test_unknown_execution_is_reconciled_without_success_assumption():
    client = TestClient(api.app)
    project = client.post("/api/projects", json={"name": "Reconciliation"}).json()
    beam = {
        "width": 200,
        "height": 400,
        "p1": {"x": 90000, "y": 0, "z": 0},
        "p2": {"x": 98000, "y": 0, "z": 0},
        "p3": {"x": 90000, "y": 200, "z": 0},
        "material": "C24",
    }
    plan = client.post("/api/plans", json={"project_id": project["id"], "beam": beam}).json()
    db = SessionLocal()
    db.query(ExecutionRecord).filter(ExecutionRecord.id == "execution-unknown-test").delete()
    db.commit()
    execution = ExecutionRecord(
        id="execution-unknown-test",
        plan_id=plan["id"],
        operation_id="unknown-op",
        idempotency_key="unknown-key",
        status="executing",
        snapshot_hash="a" * 64,
        cadwork_ids_json="[]",
    )
    db.add(execution)
    db.commit()
    db.close()

    reconcile = client.post("/api/executions/execution-unknown-test/reconcile")
    assert reconcile.status_code == 200
    assert reconcile.json()["status"] == "result_unknown"
    assert reconcile.json()["error_code"] == "E_RESULT_UNKNOWN"
