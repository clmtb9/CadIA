"""Local file transport used to prepare Link/Plugin handoff without Cadwork."""

import json
import time
import uuid
from pathlib import Path
from typing import Iterator


MAX_REQUEST_BYTES = 256 * 1024


class TransportError(RuntimeError):
    pass


class FilePluginTransport:
    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def enqueue(self, command: dict[str, object]) -> str:
        encoded = json.dumps(command, ensure_ascii=False).encode("utf-8")
        if len(encoded) > MAX_REQUEST_BYTES:
            raise TransportError("E_PAYLOAD_TOO_LARGE: commande supérieure à 256 Ko")
        message_id = str(uuid.uuid4())
        request_path = self.directory / f"{message_id}.request.json"
        request_path.write_bytes(encoded)
        return message_id

    def poll_response(
        self,
        message_id: str,
        timeout_seconds: float = 5.0,
        poll_interval_seconds: float = 0.05,
    ) -> dict[str, object]:
        deadline = time.monotonic() + timeout_seconds
        response_path = self.directory / f"{message_id}.response.json"
        while time.monotonic() < deadline:
            if response_path.exists():
                try:
                    response = json.loads(response_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError as exc:
                    raise TransportError("E_PLUGIN_PROTOCOL_MISMATCH: réponse JSON invalide") from exc
                if not isinstance(response, dict):
                    raise TransportError("E_PLUGIN_PROTOCOL_MISMATCH: réponse non objet")
                return response
            time.sleep(poll_interval_seconds)
        return {
            "status": "result_unknown",
            "error_code": "E_TIMEOUT",
            "message": "Aucune réponse Plugin reçue avant expiration.",
            "execution_mode": "SIMULATION",
        }

    def acknowledge(self, message_id: str) -> None:
        ack_path = self.directory / f"{message_id}.ack"
        ack_path.write_text("ack", encoding="ascii")

    def pending_requests(self) -> Iterator[tuple[str, dict[str, object]]]:
        for request_path in sorted(self.directory.glob("*.request.json")):
            message_id = request_path.name.removesuffix(".request.json")
            try:
                payload = json.loads(request_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                yield message_id, payload
