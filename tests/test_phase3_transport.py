import importlib.util
import io
import json
import sys
import threading
import time
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

import cadia_api.main as api
from cadia_link.transport import FilePluginTransport, TransportError
from fake_cadwork.adapter import FakeCadwork


def _load_module(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_file_transport_round_trip(tmp_path):
    transport = FilePluginTransport(tmp_path)
    message_id = transport.enqueue({
        "protocol_version": "3.0.0",
        "action": "hello",
    })
    pending = list(transport.pending_requests())
    assert pending[0][0] == message_id

    response_path = tmp_path / f"{message_id}.response.json"
    response_path.write_text(
        json.dumps({
            "status": "ok",
            "execution_mode": "SIMULATION",
        }),
        encoding="utf-8",
    )
    response = transport.poll_response(message_id, timeout_seconds=1)
    assert response["status"] == "ok"
    transport.acknowledge(message_id)
    assert (tmp_path / f"{message_id}.ack").exists()


def test_file_transport_rejects_oversized_payload(tmp_path):
    transport = FilePluginTransport(tmp_path)
    try:
        transport.enqueue({"payload": "x" * 300_000})
    except TransportError as exc:
        assert "E_PAYLOAD_TOO_LARGE" in str(exc)
    else:
        raise AssertionError("Le payload devait être refusé")


def test_api_transport_requires_pairing_and_is_idempotent():
    client = TestClient(api.app)
    unpaired = client.post(
        "/api/link/transport/enqueue",
        json={
            "operation_id": "op-1",
            "idempotency_key": "plan-op",
            "command": {"protocol_version": "3.0.0", "action": "hello"},
        },
    )
    assert unpaired.status_code == 401

    pair = client.post("/api/link/pair", json={"device_id": "transport-test"})
    token = pair.json()["link_token"]
    headers = {"X-CadIA-Link-Token": token}
    first = client.post(
        "/api/link/transport/enqueue",
        headers=headers,
        json={
            "operation_id": "op-1",
            "idempotency_key": "transport-plan-op",
            "command": {"protocol_version": "3.0.0", "action": "hello"},
        },
    )
    assert first.status_code == 200
    duplicate = client.post(
        "/api/link/transport/enqueue",
        headers=headers,
        json={
            "operation_id": "op-1",
            "idempotency_key": "transport-plan-op",
            "command": {"protocol_version": "3.0.0", "action": "hello"},
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["error_code"] == "E_PLAN_REPLAYED"

    pulled = client.get("/api/link/transport/pull", headers=headers)
    assert pulled.status_code == 200
    assert pulled.json()["status"] == "sent"

    result = client.post(
        "/api/link/transport/result",
        headers=headers,
        json={
            "job_id": pulled.json()["job_id"],
            "status": "result_unknown",
            "error_code": "E_RESULT_UNKNOWN",
            "error_detail": "Réponse synthétique.",
        },
    )
    assert result.status_code == 200
    assert result.json()["status"] == "acknowledged"


def test_live_bridge_end_to_end_execute_reconcile_and_rollback(tmp_path, monkeypatch):
    """End-to-end API <-> live_bridge directory <-> P3-06 worker loop <-> Plugin."""
    repo_root = Path(__file__).resolve().parents[1]
    p3_06 = _load_module("p3_06_bridge", repo_root / "phase3" / "P3-06.py")
    plugin = _load_module("plugin_bridge", repo_root / "cadwork_plugin" / "src" / "plugin.py")

    assert p3_06.CONFIRMATION == ""
    buf = io.StringIO()
    old_stdout = sys.stdout
    try:
        sys.stdout = buf
        p3_06.main()
    finally:
        sys.stdout = old_stdout
    assert "BLOQUE" in buf.getvalue()

    monkeypatch.setenv("CADIA_BRIDGE_DIR", str(tmp_path))
    client = TestClient(api.app)

    offline = client.get("/api/cadwork/bridge/status").json()
    assert offline["connected"] is False

    adapter = FakeCadwork(document_name="TestPython.3d")
    executed_markers: set[str] = set()
    shared_token = p3_06.ensure_bridge_token(tmp_path)
    stop_flag = threading.Event()

    def worker():
        while not stop_flag.is_set():
            p3_06.write_bridge_heartbeat(tmp_path, "listening", adapter)
            p3_06.process_bridge_directory_once(
                tmp_path,
                plugin,
                adapter,
                executed_markers,
                expected_token=shared_token,
            )
            time.sleep(0.03)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if client.get("/api/cadwork/bridge/status").json()["connected"]:
                break
            time.sleep(0.03)
        status_live = client.get("/api/cadwork/bridge/status").json()
        assert status_live["connected"] is True
        assert status_live["document_name"] == "TestPython.3d"

        # Processus tiers non autorisé déposant une requête sans bridge_token -> E_LINK_NOT_PAIRED
        rogue_transport = FilePluginTransport(tmp_path)
        rogue_id = rogue_transport.enqueue({"protocol_version": "3.0.0", "action": "read_snapshot"})
        rogue_resp = rogue_transport.poll_response(rogue_id, timeout_seconds=1.5)
        rogue_transport.acknowledge(rogue_id)
        assert rogue_resp["error_code"] == "E_LINK_NOT_PAIRED"

        snap = client.get("/api/cadwork/bridge/snapshot")
        assert snap.status_code == 200
        assert snap.json()["element_count"] == 0
        assert snap.json()["document_name"] == "TestPython.3d"

        offset = 300000.0 + (uuid.uuid4().int % 30000) * 10.0
        project = client.post("/api/projects", json={"name": "Pont Live"}).json()
        plan = client.post(
            "/api/plans",
            json={
                "project_id": project["id"],
                "beam": {
                    "width": 200.0,
                    "height": 400.0,
                    "p1": {"x": offset, "y": 0.0, "z": 0.0},
                    "p2": {"x": offset + 8000.0, "y": 0.0, "z": 0.0},
                    "p3": {"x": offset, "y": 200.0, "z": 0.0},
                    "material": "GL24h",
                },
                "base_snapshot_hash": snap.json()["snapshot_hash"],
                "expected_document": "TestPython.3d",
            },
        ).json()
        client.post(f"/api/plans/{plan['id']}/approve", json={"approved_by": "Dessinateur"})

        # Si l'utilisateur bascule sur un autre fichier .3d dans Cadwork -> E_DOCUMENT_MISMATCH
        adapter.document_name = "ProjetClient.3d"
        wrong_doc_exec = client.post(f"/api/plans/{plan['id']}/execute-cadwork")
        assert wrong_doc_exec.status_code == 409
        assert wrong_doc_exec.json()["detail"]["error_code"] == "E_DOCUMENT_MISMATCH"
        adapter.document_name = "TestPython.3d"

        # Remet le plan à approved pour l'exécution valide sur le bon fichier
        plan2 = client.post(
            "/api/plans",
            json={
                "project_id": project["id"],
                "beam": {
                    "width": 200.0,
                    "height": 400.0,
                    "p1": {"x": offset, "y": 0.0, "z": 0.0},
                    "p2": {"x": offset + 8000.0, "y": 0.0, "z": 0.0},
                    "p3": {"x": offset, "y": 200.0, "z": 0.0},
                    "material": "GL24h",
                },
                "base_snapshot_hash": snap.json()["snapshot_hash"],
                "expected_document": "TestPython.3d",
            },
        ).json()
        client.post(f"/api/plans/{plan2['id']}/approve", json={"approved_by": "Dessinateur"})

        exec_res = client.post(f"/api/plans/{plan2['id']}/execute-cadwork")
        assert exec_res.status_code == 200
        exec_json = exec_res.json()
        assert exec_json["status"] == "succeeded"
        eid = exec_json["cadwork_ids"][0]
        assert adapter.get_user_attribute(eid, 2) == f"cadia:{plan2['id']}:op:1"

        # Déplacement manuel -> rollback refusé avec E_ROLLBACK_PARTIAL
        adapter.elements[eid]["p1"]["y"] = 250.0
        adapter.elements[eid]["p2"]["y"] = 250.0
        partial_rb = client.post(
            f"/api/plans/{plan2['id']}/rollback-cadwork",
            json={"confirm_delete": True},
        )
        assert partial_rb.status_code == 409
        assert partial_rb.json()["detail"]["error_code"] == "E_ROLLBACK_PARTIAL"
        assert eid in adapter.get_all_identifiable_element_ids()

        # Suppression forcée explicite de la pièce déplacée
        forced_rb = client.post(
            f"/api/plans/{plan2['id']}/rollback-cadwork",
            json={"confirm_delete": True, "force_modified": True},
        )
        assert forced_rb.status_code == 200
        assert forced_rb.json()["status"] == "rolled_back"
        assert eid not in adapter.get_all_identifiable_element_ids()
    finally:
        stop_flag.set()
        thread.join(timeout=1.0)
