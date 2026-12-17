"""Local file transport used for Link <-> Cadwork Plugin handoff."""

from __future__ import annotations

import json
import secrets
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator


MAX_REQUEST_BYTES = 256 * 1024
BRIDGE_TOKEN_FILENAME = ".bridge_token"


def ensure_shared_bridge_token(directory: str | Path) -> str:
    """Create or read the shared local secret authenticating Link <-> Plugin files."""
    target_dir = Path(directory)
    target_dir.mkdir(parents=True, exist_ok=True)
    token_path = target_dir / BRIDGE_TOKEN_FILENAME
    if token_path.exists():
        existing = token_path.read_text(encoding="ascii").strip()
        if len(existing) >= 32:
            return existing
    token = secrets.token_urlsafe(32)
    tmp = target_dir / f"{BRIDGE_TOKEN_FILENAME}.tmp"
    tmp.write_text(token, encoding="ascii")
    _replace_with_windows_retry(tmp, token_path)
    return token


class TransportError(RuntimeError):
    pass


def _replace_with_windows_retry(src: Path, dst: Path, retries: int = 10) -> None:
    for attempt in range(retries):
        try:
            src.replace(dst)
            return
        except PermissionError:
            if attempt + 1 >= retries:
                raise
            time.sleep(0.015)


class FilePluginTransport:
    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def enqueue(self, command: dict[str, object], message_id: str | None = None) -> str:
        encoded = json.dumps(command, ensure_ascii=False).encode("utf-8")
        if len(encoded) > MAX_REQUEST_BYTES:
            raise TransportError("E_PAYLOAD_TOO_LARGE: commande supérieure à 256 Ko")
        active_id = message_id or str(uuid.uuid4())
        temp_path = self.directory / f"{active_id}.request.tmp"
        request_path = self.directory / f"{active_id}.request.json"
        temp_path.write_bytes(encoded)
        _replace_with_windows_retry(temp_path, request_path)
        return active_id

    def write_response(self, message_id: str, response: dict[str, object]) -> Path:
        encoded = json.dumps(response, ensure_ascii=False).encode("utf-8")
        if len(encoded) > MAX_REQUEST_BYTES:
            raise TransportError("E_PAYLOAD_TOO_LARGE: réponse supérieure à 256 Ko")
        temp_path = self.directory / f"{message_id}.response.tmp"
        response_path = self.directory / f"{message_id}.response.json"
        temp_path.write_bytes(encoded)
        _replace_with_windows_retry(temp_path, response_path)
        return response_path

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
                    raw_text = response_path.read_text(encoding="utf-8")
                except PermissionError:
                    time.sleep(poll_interval_seconds)
                    continue
                try:
                    response = json.loads(raw_text)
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
            if (self.directory / f"{message_id}.ack").exists():
                continue
            if (self.directory / f"{message_id}.response.json").exists():
                continue
            try:
                payload = json.loads(request_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                yield message_id, payload

    def process_pending_with_plugin(
        self,
        process_command_fn: Callable[[str, Any, Iterable[str] | None], str],
        adapter: Any = None,
        executed_markers: set[str] | None = None,
    ) -> list[tuple[str, dict[str, object]]]:
        processed: list[tuple[str, dict[str, object]]] = []
        seen = executed_markers if executed_markers is not None else set()
        for message_id, payload in list(self.pending_requests()):
            raw_response = process_command_fn(
                json.dumps(payload, ensure_ascii=False),
                adapter,
                seen,
            )
            parsed = json.loads(raw_response)
            self.write_response(message_id, parsed)
            key = payload.get("idempotency_key")
            if isinstance(key, str) and parsed.get("status") in ("success", "succeeded"):
                seen.add(key)
            processed.append((message_id, parsed))
        return processed
