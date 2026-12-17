import datetime
import importlib.util
import io
import json
import sys
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

import cadia_api.main as api
from cadia_api.storage import ExecutionRecord, PlanRecord, SessionLocal
from cadia_link import CadIALink
from cadia_link.transport import FilePluginTransport
from fake_cadwork.adapter import FakeCadwork


def _unique_beam(offset_x: float) -> dict[str, object]:
    return {
        "width": 200.0,
        "height": 400.0,
        "p1": {"x": offset_x, "y": 0.0, "z": 0.0},
        "p2": {"x": offset_x + 8000.0, "y": 0.0, "z": 0.0},
        "p3": {"x": offset_x, "y": 200.0, "z": 0.0},
        "material": "C24",
    }


def test_link_pair_and_hello():
    link = CadIALink(api_base_url="http://127.0.0.1:8000")
    link._request = lambda method, path, payload=None, authenticated=False: (  # type: ignore[method-assign]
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
    hello = link.hello(
        cadwork_version="2025",
        embedded_python="3.12.7",
        capabilities=["create_beam"],
    )
    assert hello["status"] == "connected"
    unsupported = link.hello(cadwork_version="2024", embedded_python="3.11.0")
    assert unsupported["error_code"] == "E_CADWORK_VERSION_UNSUPPORTED"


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

    wrong_cadwork = client.post(
        "/api/link/hello",
        headers={"X-CadIA-Link-Token": token},
        json={
            "protocol_version": "3.0.0",
            "link_version": "0.1.0",
            "cadwork_version": "2023",
            "embedded_python": "3.10.0",
            "device_id": "test-device",
            "capabilities": ["create_beam"],
        },
    )
    assert wrong_cadwork.status_code == 409
    assert wrong_cadwork.json()["detail"]["error_code"] == "E_CADWORK_VERSION_UNSUPPORTED"


def _load_plugin():
    path = Path(__file__).resolve().parents[1] / "cadwork_plugin" / "src" / "plugin.py"
    spec = importlib.util.spec_from_file_location("cadia_plugin_phase3", path)
    assert spec is not None and spec.loader is not None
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

    executed = json.loads(
        plugin.process_command(json.dumps(approved), adapter=Adapter(), executed_markers=[])
    )
    assert executed["status"] == "success"
    duplicate = json.loads(
        plugin.process_command(
            json.dumps(approved),
            adapter=Adapter(),
            executed_markers=["plan-op"],
        )
    )
    assert duplicate["error_code"] == "E_PLAN_REPLAYED"


def test_plugin_hello_reports_no_real_cadwork_access():
    plugin = _load_plugin()
    hello = json.loads(
        plugin.process_command(
            json.dumps({
                "protocol_version": "3.0.0",
                "action": "hello",
            })
        )
    )
    assert hello["status"] == "ok"
    assert hello["execution_mode"] == "SIMULATION"
    assert "create_beam" in hello["capabilities"]
    assert "rollback_plan" in hello["capabilities"]
    assert "reconcile_plan" in hello["capabilities"]


def test_plugin_marker_idempotence_occupied_attribute_and_file_transport_bridge(tmp_path):
    plugin = _load_plugin()
    fake = FakeCadwork()
    transport = FilePluginTransport(tmp_path)

    link = CadIALink()
    link.paired = True
    link.capabilities = ["read_snapshot", "create_beam", "reconcile_plan", "rollback_plan"]

    snap_msg = transport.enqueue({"protocol_version": "3.0.0", "action": "read_snapshot"})
    transport.process_pending_with_plugin(plugin.process_command, adapter=fake)
    snap_before = transport.poll_response(snap_msg, timeout_seconds=1)
    transport.acknowledge(snap_msg)
    assert snap_before["status"] == "ok"
    assert snap_before["element_count"] == 0

    beam_params = _unique_beam(0.0)
    cmd = {
        "protocol_version": "3.0.0",
        "action": "execute_plan",
        "idempotency_key": "plan-1:op-1",
        "marker": "cadia:plan-1:op-1",
        "marker_attribute": 2,
        "expected_snapshot_hash": snap_before["snapshot_hash"],
        "expected_plan_hash": "hash-1",
        "plan": {
            "plan_id": "plan-1",
            "plan_hash": "hash-1",
            "status": "approved",
            "approval": {"signature": "sig-1"},
        },
        "creation_result": {
            "status": "success",
            "action": "create_rectangular_beam_points",
            "parameters": beam_params,
        },
    }
    first_id = transport.enqueue(cmd)
    transport.process_pending_with_plugin(plugin.process_command, adapter=fake)
    first_resp = transport.poll_response(first_id, timeout_seconds=1)
    transport.acknowledge(first_id)
    assert first_resp["status"] == "success"
    assert first_resp["marker"] == "cadia:plan-1:op-1"
    created_eid = first_resp["cadwork_ids"][0]
    assert fake.get_user_attribute(created_eid, 2) == "cadia:plan-1:op-1"

    # Renvoi identique vers une nouvelle instance Plugin (executed_markers vide) :
    # le marqueur relu dans FakeCadwork empêche toute duplication !
    replay_resp = json.loads(plugin.process_command(json.dumps(cmd), adapter=fake))
    assert replay_resp["status"] == "success"
    assert replay_resp["reconciled_existing"] is True
    assert replay_resp["cadwork_ids"] == [created_eid]
    assert len(fake.get_all_identifiable_element_ids()) == 1

    # Vérifie que l'écrasement silencieux d'un attribut utilisateur occupé est refusé (E_MARKER_FAILED)
    class PreOccupiedFake(FakeCadwork):
        def create_rectangular_beam_points(self, *args, **kwargs):
            eid = super().create_rectangular_beam_points(*args, **kwargs)
            self.set_user_attribute([eid], 2, "VALEUR_CLIENT_EXISTANTE")
            return eid

    occupied_fake = PreOccupiedFake()
    occupied_cmd = dict(cmd)
    occupied_cmd["idempotency_key"] = "plan-2:op-1"
    occupied_cmd["marker"] = "cadia:plan-2:op-1"
    occupied_cmd.pop("expected_snapshot_hash", None)
    occupied_resp = json.loads(
        plugin.process_command(json.dumps(occupied_cmd), adapter=occupied_fake)
    )
    assert occupied_resp["status"] == "result_unknown"
    assert occupied_resp["error_code"] == "E_MARKER_FAILED"


def test_batch_execution_is_persistent_and_idempotent():
    client = TestClient(api.app)
    project = client.post("/api/projects", json={"name": "Lot Phase 3"}).json()
    beam = _unique_beam(70000.0)
    plan = client.post("/api/plans", json={"project_id": project["id"], "beam": beam}).json()
    approved = client.post(
        f"/api/plans/{plan['id']}/approve",
        json={"approved_by": "Utilisateur test"},
    )
    assert approved.status_code == 200

    batch = client.post(f"/api/plans/{plan['id']}/batch")
    assert batch.status_code == 200
    assert batch.json()["status"] == "succeeded"
    assert batch.json()["marker"] == f"cadia:{plan['id']}:op:1"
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
    beam = _unique_beam(90000.0)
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

    confirmed_absent = client.post(
        "/api/executions/execution-unknown-test/reconcile",
        json={"confirm_readback": True},
    )
    assert confirmed_absent.status_code == 200
    assert confirmed_absent.json()["status"] == "failed"
    assert confirmed_absent.json()["error_code"] == "E_ELEMENT_NOT_FOUND"


def test_section_11_nominal_and_all_eight_failure_scenarios():
    """Verify §11 nominal lifecycle + all 8 mandatory failure scenarios in local SIMULATION."""
    client = TestClient(api.app)
    project = client.post("/api/projects", json={"name": "Section 11"}).json()

    # --- Scénario nominal (création -> relecture/marqueur -> annulation confirmée) ---
    base_offset = 150000.0 + (uuid.uuid4().int % 50000) * 10.0
    nominal_beam = _unique_beam(base_offset)
    plan_nom = client.post(
        "/api/plans",
        json={
            "project_id": project["id"],
            "beam": nominal_beam,
            "capture_snapshot": True,
        },
    ).json()
    assert plan_nom["base_snapshot_hash"].startswith("sha256:")
    client.post(f"/api/plans/{plan_nom['id']}/approve", json={"approved_by": "Dessinateur"})

    # Scénario d'échec 1 : Cadwork fermé ou mauvais document -> refus avant toute modification
    closed_res = client.post(
        f"/api/plans/{plan_nom['id']}/batch",
        json={"cadwork_connected": False},
    )
    assert closed_res.status_code == 503
    assert closed_res.json()["detail"]["error_code"] == "E_CADWORK_NOT_CONNECTED"

    wrong_doc = client.post(
        f"/api/plans/{plan_nom['id']}/batch",
        json={"expected_document": "TestPython.3d", "active_document": "ClientProjet.3d"},
    )
    assert wrong_doc.status_code == 409
    assert wrong_doc.json()["detail"]["error_code"] == "E_DOCUMENT_MISMATCH"

    # Exécution nominale réussie
    exec_nom = client.post(f"/api/plans/{plan_nom['id']}/batch")
    assert exec_nom.status_code == 200
    created_id = exec_nom.json()["cadwork_ids"][0]
    assert api.fake_cw.get_user_attribute(created_id, 2) == f"cadia:{plan_nom['id']}:op:1"
    assert api.fake_cw.get_length(created_id) == 8000.0

    # Scénario d'échec 6 : renvoi du même plan -> aucune duplication
    replay_res = client.post(f"/api/plans/{plan_nom['id']}/batch")
    assert replay_res.status_code == 409
    assert replay_res.json()["detail"]["error_code"] == "E_PLAN_REPLAYED"

    # Annulation sans confirm_delete explicite -> refusée
    unconfirmed_rb = client.post(
        f"/api/plans/{plan_nom['id']}/rollback",
        json={"confirm_delete": False},
    )
    assert unconfirmed_rb.status_code == 409
    assert unconfirmed_rb.json()["detail"]["error_code"] == "E_APPROVAL_INVALID"

    # Scénario d'échec 7 : poutre déplacée à la main puis annulation -> signalement, pas de suppression silencieuse
    api.fake_cw.elements[created_id]["p1"]["y"] = 500.0
    api.fake_cw.elements[created_id]["p2"]["y"] = 500.0
    moved_rb = client.post(
        f"/api/plans/{plan_nom['id']}/rollback",
        json={"confirm_delete": True},
    )
    assert moved_rb.status_code == 409
    assert moved_rb.json()["detail"]["error_code"] == "E_ROLLBACK_PARTIAL"
    assert moved_rb.json()["detail"]["modified_element_ids"] == [created_id]
    assert created_id in api.fake_cw.get_all_identifiable_element_ids()

    # Remise à la position initiale puis annulation nominale confirmée -> supprimée
    api.fake_cw.elements[created_id]["p1"]["y"] = 0.0
    api.fake_cw.elements[created_id]["p2"]["y"] = 0.0
    ok_rb = client.post(
        f"/api/plans/{plan_nom['id']}/rollback",
        json={"confirm_delete": True},
    )
    assert ok_rb.status_code == 200
    assert ok_rb.json()["status"] == "rolled_back"
    assert created_id not in api.fake_cw.get_all_identifiable_element_ids()

    # --- Scénario d'échec 2 : plan approuvé mais expiré ---
    plan_exp = client.post(
        "/api/plans",
        json={"project_id": project["id"], "beam": _unique_beam(base_offset + 20000.0)},
    ).json()
    client.post(f"/api/plans/{plan_exp['id']}/approve", json={"approved_by": "Dessinateur"})
    db = SessionLocal()
    rec_exp = db.query(PlanRecord).filter(PlanRecord.id == plan_exp["id"]).first()
    assert rec_exp is not None
    app_data = json.loads(rec_exp.approval_json)
    app_data["expires_at"] = (
        datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=1)
    ).isoformat()
    rec_exp.approval_json = json.dumps(app_data)
    db.commit()
    db.close()

    expired_res = client.post(f"/api/plans/{plan_exp['id']}/batch")
    assert expired_res.status_code == 410
    assert expired_res.json()["detail"]["error_code"] == "E_APPROVAL_EXPIRED"

    # --- Scénario d'échec 3 : plan modifié après approbation (hash altéré) ---
    plan_mod = client.post(
        "/api/plans",
        json={"project_id": project["id"], "beam": _unique_beam(base_offset + 40000.0)},
    ).json()
    client.post(f"/api/plans/{plan_mod['id']}/approve", json={"approved_by": "Dessinateur"})
    db = SessionLocal()
    rec_mod = db.query(PlanRecord).filter(PlanRecord.id == plan_mod["id"]).first()
    assert rec_mod is not None
    tampered_beam = _unique_beam(base_offset + 40000.0)
    tampered_beam["width"] = 300.0
    rec_mod.plan_json = json.dumps(tampered_beam)
    db.commit()
    db.close()

    tampered_res = client.post(f"/api/plans/{plan_mod['id']}/batch")
    assert tampered_res.status_code == 409
    assert tampered_res.json()["detail"]["error_code"] == "E_PLAN_HASH_MISMATCH"

    # --- Scénario d'échec 4 : modèle modifié à la main après la planification ---
    plan_snap = client.post(
        "/api/plans",
        json={
            "project_id": project["id"],
            "beam": _unique_beam(base_offset + 60000.0),
            "capture_snapshot": True,
        },
    ).json()
    client.post(f"/api/plans/{plan_snap['id']}/approve", json={"approved_by": "Dessinateur"})
    manual_id = api.fake_cw.create_rectangular_beam_points(
        100.0,
        100.0,
        {"x": base_offset + 75000.0, "y": 0.0, "z": 0.0},
        {"x": base_offset + 76000.0, "y": 0.0, "z": 0.0},
        {"x": base_offset + 75000.0, "y": 100.0, "z": 0.0},
    )
    changed_res = client.post(f"/api/plans/{plan_snap['id']}/batch")
    assert changed_res.status_code == 409
    assert changed_res.json()["detail"]["error_code"] == "E_MODEL_CHANGED"
    api.fake_cw.delete_elements([manual_id])

    # --- Scénario d'échec 5 : coupure en pleine exécution -> résultat_inconnu puis réconciliation ---
    cut_beam = _unique_beam(base_offset + 90000.0)
    plan_cut = client.post(
        "/api/plans",
        json={"project_id": project["id"], "beam": cut_beam},
    ).json()
    cut_eid = api.fake_cw.create_rectangular_beam_points(
        200.0,
        400.0,
        cut_beam["p1"],  # type: ignore[arg-type]
        cut_beam["p2"],  # type: ignore[arg-type]
        cut_beam["p3"],  # type: ignore[arg-type]
    )
    cut_key = f"{plan_cut['id']}:op:1"
    api.fake_cw.set_user_attribute([cut_eid], 2, f"cadia:{cut_key}")

    db = SessionLocal()
    cut_exec_id = f"execution-cut-{uuid.uuid4()}"
    db.add(
        ExecutionRecord(
            id=cut_exec_id,
            plan_id=plan_cut["id"],
            operation_id=cut_key,
            idempotency_key=cut_key,
            status="result_unknown",
            snapshot_hash="b" * 64,
            cadwork_ids_json="[]",
            error_code="E_TIMEOUT",
        )
    )
    db.commit()
    db.close()

    count_before = len(api.fake_cw.get_all_identifiable_element_ids())
    reconciled_cut = client.post(f"/api/executions/{cut_exec_id}/reconcile")
    assert reconciled_cut.status_code == 200
    assert reconciled_cut.json()["status"] == "succeeded"
    assert reconciled_cut.json()["cadwork_ids"] == [cut_eid]
    assert len(api.fake_cw.get_all_identifiable_element_ids()) == count_before

    # --- Scénario d'échec 8 : fournisseur IA indisponible -> formulaire et exécution restent possibles ---
    from cadia_core.provider import CoreResponse

    original_provider = api.cadia_core.provider

    class DownProvider:
        model = "unavailable-provider"
        last_usage: dict[str, int] = {}

        def propose(self, message, context):
            return CoreResponse(
                intent="ai_unavailable",
                message="E_AI_UNAVAILABLE: Service IA hors ligne",
                needs_clarification=False,
            )

    try:
        api.cadia_core.provider = DownProvider()  # type: ignore[assignment]
        chat_down = client.post(
            "/api/chat",
            headers={"Authorization": "Bearer token-user-2"},
            json={"message": "Crée une poutre de 8 mètres, section 200 x 400", "project_id": project["id"]},
        )
        assert chat_down.status_code == 200
        assert chat_down.json()["intent"] == "ai_unavailable"

        fallback_plan = client.post(
            "/api/plans",
            json={"project_id": project["id"], "beam": _unique_beam(base_offset + 120000.0)},
        )
        assert fallback_plan.status_code == 200
        fb_id = fallback_plan.json()["id"]
        assert client.post(f"/api/plans/{fb_id}/approve", json={"approved_by": "Dessinateur"}).status_code == 200
        fb_exec = client.post(f"/api/plans/{fb_id}/batch")
        assert fb_exec.status_code == 200
        assert fb_exec.json()["status"] == "succeeded"
    finally:
        api.cadia_core.provider = original_provider


def test_p3_05_script_is_blocked_by_default_and_discovered_by_launcher():
    from phase3.CADIA_TEST_LAUNCHER import discover_tests

    repo_root = Path(__file__).resolve().parents[1]
    discovered = dict(discover_tests(repo_root))
    assert "P3-05" in discovered

    spec = importlib.util.spec_from_file_location("p3_05_mod", discovered["P3-05"])
    assert spec is not None and spec.loader is not None
    p3_05 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(p3_05)
    assert p3_05.CONFIRMATION == ""

    buf = io.StringIO()
    old_stdout = sys.stdout
    try:
        sys.stdout = buf
        p3_05.main()
    finally:
        sys.stdout = old_stdout
    assert "BLOQUE" in buf.getvalue()


def test_chunked_batch_stop_between_chunks_stop_on_error_and_link_relay(tmp_path):
    client = TestClient(api.app)
    project = client.post("/api/projects", json={"name": "Lots Multi-Operations"}).json()
    base = 600000.0 + (uuid.uuid4().int % 40000) * 10.0

    # 1. Arrêt entre deux lots (chunk_size=2, 3 opérations, stop_after_chunk=1)
    stopped_batch = client.post(
        "/api/batches/execute",
        json={
            "project_id": project["id"],
            "chunk_size": 2,
            "stop_after_chunk": 1,
            "operations": [
                _unique_beam(base),
                _unique_beam(base + 10000.0),
                _unique_beam(base + 20000.0),
            ],
        },
    )
    assert stopped_batch.status_code == 200
    sb_json = stopped_batch.json()
    assert sb_json["status"] == "stopped"
    assert len(sb_json["completed_operations"]) == 2
    assert len(sb_json["skipped_operations"]) == 1
    assert sb_json["skipped_operations"][0]["reason"] == "stopped_between_chunks"

    # 2. Arrêt à la première erreur (opération 2 invalide -> opération 3 ignorée)
    bad_op = dict(_unique_beam(base + 40000.0))
    bad_op["width"] = 0.0
    err_batch = client.post(
        "/api/batches/execute",
        json={
            "project_id": project["id"],
            "chunk_size": 2,
            "operations": [
                _unique_beam(base + 30000.0),
                bad_op,
                _unique_beam(base + 50000.0),
            ],
        },
    )
    assert err_batch.status_code == 200
    eb_json = err_batch.json()
    assert eb_json["status"] == "partially_failed"
    assert len(eb_json["completed_operations"]) == 1
    assert eb_json["failed_operation"]["operation_index"] == 2
    assert eb_json["skipped_operations"] == [
        {"operation_index": 3, "status": "skipped", "reason": "stopped_on_first_error"}
    ]

    # 3. Relais CadIALink autonome (pull -> FilePluginTransport + bridge_token -> result)
    plugin = _load_plugin()
    transport = FilePluginTransport(tmp_path)
    link = CadIALink(api_base_url="http://testserver")

    def _local_request(method, path, payload=None, authenticated=False):
        headers = {"X-CadIA-Link-Token": link.link_token} if authenticated and link.link_token else {}
        resp = client.request(method, path, json=payload, headers=headers)
        return resp.json()

    link._request = _local_request  # type: ignore[method-assign]
    assert link.pair("win-session-agent")["status"] == "paired"
    assert link.hello(cadwork_version="2025 build 533", embedded_python="3.12.7")["status"] == "connected"

    enq = client.post(
        "/api/link/transport/enqueue",
        headers={"X-CadIA-Link-Token": str(link.link_token)},
        json={
            "operation_id": "relay-op-1",
            "idempotency_key": f"relay-{uuid.uuid4()}",
            "command": {"protocol_version": "3.0.0", "action": "read_snapshot"},
        },
    )
    assert enq.status_code == 200

    fake = FakeCadwork(document_name="TestPython.3d")
    stop_evt = False

    def _respond_once():
        for _ in range(40):
            if stop_evt:
                break
            transport.process_pending_with_plugin(plugin.process_command, adapter=fake)
            import time as _t
            _t.sleep(0.02)

    import threading as _th
    worker = _th.Thread(target=_respond_once, daemon=True)
    worker.start()
    try:
        relayed = link.relay_once(transport, timeout_seconds=2.0)
        assert relayed["plugin_status"] == "ok"
        assert relayed["api_ack"]["status"] == "acknowledged"
    finally:
        stop_evt = True
        worker.join(timeout=1.0)

    # 4. P3-07 bloqué par défaut et découvert par CADIA_LAUNCHER
    from phase3.CADIA_TEST_LAUNCHER import discover_tests

    repo_root = Path(__file__).resolve().parents[1]
    discovered = dict(discover_tests(repo_root))
    assert "P3-07" in discovered
    spec7 = importlib.util.spec_from_file_location("p3_07_mod", discovered["P3-07"])
    assert spec7 is not None and spec7.loader is not None
    p3_07 = importlib.util.module_from_spec(spec7)
    spec7.loader.exec_module(p3_07)
    assert p3_07.CONFIRMATION == ""
