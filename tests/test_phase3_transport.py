import json

from fastapi.testclient import TestClient

import cadia_api.main as api
from cadia_link.transport import FilePluginTransport, TransportError


def test_file_transport_round_trip(tmp_path):
    transport = FilePluginTransport(tmp_path)
    message_id = transport.enqueue({
        "protocol_version": "3.0.0",
        "action": "hello",
    })
    pending = list(transport.pending_requests())
    assert pending[0][0] == message_id

    response_path = tmp_path / f"{message_id}.response.json"
    response_path.write_text(json.dumps({
        "status": "ok",
        "execution_mode": "SIMULATION",
    }), encoding="utf-8")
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
    unpaired = client.post("/api/link/transport/enqueue", json={
        "operation_id": "op-1",
        "idempotency_key": "plan-op",
        "command": {"protocol_version": "3.0.0", "action": "hello"},
    })
    assert unpaired.status_code == 401

    pair = client.post("/api/link/pair", json={"device_id": "transport-test"})
    token = pair.json()["link_token"]
    headers = {"X-CadIA-Link-Token": token}
    first = client.post("/api/link/transport/enqueue", headers=headers, json={
        "operation_id": "op-1",
        "idempotency_key": "transport-plan-op",
        "command": {"protocol_version": "3.0.0", "action": "hello"},
    })
    assert first.status_code == 200
    duplicate = client.post("/api/link/transport/enqueue", headers=headers, json={
        "operation_id": "op-1",
        "idempotency_key": "transport-plan-op",
        "command": {"protocol_version": "3.0.0", "action": "hello"},
    })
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
