import json
import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

import cadia_api.main as api
from cadia_link import CadIALink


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
