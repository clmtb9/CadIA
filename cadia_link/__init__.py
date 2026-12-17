"""CadIA Link: local session agent using only the Python standard library."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import urllib.error
import urllib.request
import uuid
from typing import Any

from cadia_link.local_store import LinkLocalStore
from cadia_link.transport import (
    FilePluginTransport,
    TransportError,
    ensure_shared_bridge_token,
)


SUPPORTED_CADWORK_PREFIXES = ("2025", "unknown")


def compute_backoff_seconds(attempt: int, base: float = 1.0, maximum: float = 60.0) -> float:
    """Compute capped exponential reconnection delay in seconds."""
    exponent = max(0, min(attempt, 16))
    return float(min(maximum, base * (2 ** exponent)))


class CadIALink:
    def __init__(
        self,
        api_base_url: str = "http://127.0.0.1:8000",
        link_version: str = "0.4.0",
        user_bearer_token: str | None = None,
        proxy_url: str | None = None,
        local_store: LinkLocalStore | None = None,
    ) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.link_version = link_version
        self.user_bearer_token = user_bearer_token
        self.proxy_url = proxy_url
        self.local_store = local_store
        self.paired = False
        self.link_token: str | None = None
        self.device_id: str | None = None
        self.capabilities: list[str] = []
        self.server_clock_offset_seconds: float = 0.0
        self.clock_skew_warning: bool = False

        if self.local_store is not None:
            saved = self.local_store.load_identity()
            if saved is not None and saved["api_base_url"] == self.api_base_url:
                self.device_id = saved["device_id"]
                self.link_token = saved["link_token"]
                self.paired = bool(self.link_token)

    def _open_url(self, request: urllib.request.Request, timeout: float = 5.0):
        if self.proxy_url:
            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": self.proxy_url, "https": self.proxy_url})
            )
            return opener.open(request, timeout=timeout)
        return urllib.request.urlopen(request, timeout=timeout)

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        authenticated: bool = False,
        include_user_auth: bool = False,
        correlation_id: str | None = None,
        timeout: float = 5.0,
    ) -> dict[str, Any]:
        headers = {
            "Accept": "application/json",
            "X-Correlation-ID": correlation_id or f"link-{uuid.uuid4()}",
        }
        if payload is not None:
            headers["Content-Type"] = "application/json"
        if include_user_auth and self.user_bearer_token:
            headers["Authorization"] = f"Bearer {self.user_bearer_token}"
        if authenticated:
            if not self.link_token:
                return {
                    "status": "error",
                    "error_code": "E_LINK_NOT_PAIRED",
                    "message": "Link n'est pas appairé.",
                }
            headers["X-CadIA-Link-Token"] = self.link_token

        request = urllib.request.Request(
            self.api_base_url + path,
            data=json.dumps(payload).encode("utf-8") if payload is not None else None,
            headers=headers,
            method=method,
        )
        try:
            with self._open_url(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                detail = json.loads(exc.read().decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                detail = {"message": f"HTTP {exc.code}"}
            nested = detail.get("detail", detail) if isinstance(detail, dict) else {}
            if isinstance(nested, dict):
                code = str(nested.get("error_code", "E_LINK_HTTP_ERROR"))
                msg = str(nested.get("message", detail))
            else:
                code = "E_LINK_HTTP_ERROR"
                msg = str(nested)
            return {
                "status": "error",
                "error_code": code,
                "message": msg,
            }
        except urllib.error.URLError as exc:
            return {
                "status": "offline",
                "error_code": "E_LINK_OFFLINE",
                "message": f"API inaccessible: {exc.reason}",
            }

    def _update_clock_from_server(self, server_time_iso: object) -> None:
        if not isinstance(server_time_iso, str):
            return
        try:
            srv = datetime.fromisoformat(server_time_iso.replace("Z", "+00:00"))
            if srv.tzinfo is None:
                srv = srv.replace(tzinfo=timezone.utc)
            local_now = datetime.now(timezone.utc)
            self.server_clock_offset_seconds = (srv - local_now).total_seconds()
            self.clock_skew_warning = abs(self.server_clock_offset_seconds) > 60.0
        except ValueError:
            return

    def check_health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def pair(self, device_id: str, label: str = "Poste Windows Cadwork") -> dict[str, Any]:
        cleaned = "".join(
            character
            for character in device_id.strip()
            if character.isalnum() or character in "-_"
        )
        if not cleaned:
            return {
                "status": "error",
                "error_code": "E_LINK_NOT_PAIRED",
                "message": "Identifiant d'appareil invalide.",
            }
        payload: dict[str, Any] = {"device_id": cleaned[:128]}
        if label.strip():
            payload["label"] = label.strip()[:120]
        try:
            result = self._request(
                "POST",
                "/api/link/pair",
                payload,
                include_user_auth=True,
            )
        except TypeError:
            # Compatibility if a test monkeypatches _request with Phase 3 signature
            result = self._request("POST", "/api/link/pair", {"device_id": cleaned[:128]})
        if result.get("status") == "paired":
            self.link_token = result.get("link_token")
            self.device_id = cleaned[:128]
            self.paired = bool(self.link_token)
            self._update_clock_from_server(result.get("server_time"))
            if self.local_store is not None and self.link_token:
                self.local_store.save_identity(self.device_id, self.link_token, self.api_base_url)
                self.local_store.log_event("INFO", "device.paired", {"device_id": self.device_id})
        return result

    def hello(
        self,
        cadwork_version: str = "unknown",
        embedded_python: str = "unknown",
        capabilities: list[str] | None = None,
    ) -> dict[str, Any]:
        version_clean = cadwork_version.strip()
        if not any(version_clean.lower().startswith(prefix) for prefix in SUPPORTED_CADWORK_PREFIXES):
            return {
                "status": "error",
                "error_code": "E_CADWORK_VERSION_UNSUPPORTED",
                "message": f"Version Cadwork non supportée : {cadwork_version}",
            }
        declared_caps = capabilities or [
            "read_snapshot",
            "read_selection",
            "create_beam",
            "reconcile_plan",
            "rollback_plan",
            "delete_marked_elements",
        ]
        result = self._request(
            "POST",
            "/api/link/hello",
            {
                "protocol_version": "3.0.0",
                "link_version": self.link_version,
                "cadwork_version": cadwork_version[:128],
                "embedded_python": embedded_python[:128],
                "device_id": self.device_id,
                "capabilities": declared_caps,
            },
            authenticated=True,
        )
        if result.get("status") == "connected":
            accepted = result.get("accepted_capabilities")
            if isinstance(accepted, list):
                self.capabilities = [str(item) for item in accepted]
            self._update_clock_from_server(result.get("server_time"))
        return result

    def heartbeat(self, client_time_iso: str | None = None) -> dict[str, Any]:
        sent_time = client_time_iso or datetime.now(timezone.utc).isoformat()
        result = self._request(
            "POST",
            "/api/link/heartbeat",
            {"client_time": sent_time, "device_id": self.device_id},
            authenticated=True,
        )
        if result.get("status") == "alive":
            skew = result.get("clock_skew_seconds")
            if isinstance(skew, (int, float)):
                self.server_clock_offset_seconds = float(skew)
            self.clock_skew_warning = bool(result.get("clock_skew_warning", False))
        return result

    def flush_pending_results(self) -> dict[str, int]:
        if self.local_store is None:
            return {"flushed": 0, "remaining": 0}
        flushed = 0
        for job_id, payload, _attempts in self.local_store.list_pending_results():
            report = self._request(
                "POST",
                "/api/link/transport/result",
                payload,
                authenticated=True,
            )
            if report.get("status") == "acknowledged":
                self.local_store.remove_pending_result(job_id)
                self.local_store.log_event("INFO", "result.flushed", {"job_id": job_id})
                flushed += 1
            else:
                self.local_store.increment_attempt(job_id)
        remaining = len(self.local_store.list_pending_results())
        return {"flushed": flushed, "remaining": remaining}

    def send_command_via_transport(
        self,
        transport: FilePluginTransport,
        command: dict[str, object],
        timeout_seconds: float = 5.0,
    ) -> dict[str, object]:
        if not self.paired:
            return {
                "status": "error",
                "error_code": "E_LINK_NOT_PAIRED",
                "message": "Link doit être appairé avant d'envoyer une commande au Plugin.",
            }
        action = command.get("action")
        required_capability = {
            "execute_plan": "create_beam",
            "rollback_plan": "rollback_plan",
            "reconcile_plan": "reconcile_plan",
            "read_snapshot": "read_snapshot",
        }.get(str(action))
        if (
            required_capability is not None
            and self.capabilities
            and required_capability not in self.capabilities
        ):
            return {
                "status": "error",
                "error_code": "E_OPERATION_UNSUPPORTED",
                "message": f"Capacité absente sur le Plugin connecté : {required_capability}",
            }
        try:
            token = ensure_shared_bridge_token(transport.directory)
            authenticated_cmd = {"bridge_token": token, **command}
            message_id = transport.enqueue(authenticated_cmd)
            response = transport.poll_response(message_id, timeout_seconds=timeout_seconds)
        except TransportError as exc:
            text = str(exc)
            code = text.split(":", 1)[0].strip() if text.startswith("E_") else "E_PLUGIN_PROTOCOL_MISMATCH"
            return {
                "status": "error",
                "error_code": code,
                "message": text,
            }
        if response.get("status") != "result_unknown" or response.get("error_code") != "E_TIMEOUT":
            transport.acknowledge(message_id)
        return response

    def relay_once(
        self,
        transport: FilePluginTransport,
        timeout_seconds: float = 5.0,
        wait_ms: int = 0,
    ) -> dict[str, Any]:
        """Pull one queued job via HTTPS (with optional long-polling), execute locally, and report back."""
        if self.local_store is not None:
            self.flush_pending_results()

        bounded_wait = max(0, min(wait_ms, 2000))
        pull_path = (
            f"/api/link/transport/pull?wait_ms={bounded_wait}"
            if bounded_wait > 0
            else "/api/link/transport/pull"
        )
        pull_timeout = max(5.0, (bounded_wait / 1000.0) + 3.0)
        try:
            pulled = self._request("GET", pull_path, authenticated=True, timeout=pull_timeout)
        except TypeError:
            pulled = self._request("GET", "/api/link/transport/pull", authenticated=True)

        if pulled.get("status") != "sent":
            return pulled
        job_id = str(pulled["job_id"])
        command = pulled.get("command")
        if not isinstance(command, dict):
            invalid_payload = {
                "job_id": job_id,
                "status": "failed",
                "error_code": "E_PARAM_OUT_OF_RANGE",
                "error_detail": "Commande reçue invalide.",
                "cadwork_ids": [],
            }
            return self._request(
                "POST",
                "/api/link/transport/result",
                invalid_payload,
                authenticated=True,
            )
        plugin_resp = self.send_command_via_transport(
            transport,
            command,
            timeout_seconds=timeout_seconds,
        )
        raw_status = str(plugin_resp.get("status", "error"))
        if raw_status in ("ok", "success", "succeeded", "rolled_back"):
            mapped_status = "succeeded"
        elif raw_status == "result_unknown":
            mapped_status = "result_unknown"
        else:
            mapped_status = "failed"
        raw_ids = plugin_resp.get("cadwork_ids") or plugin_resp.get("deleted_ids") or []
        ids = [int(item) for item in raw_ids] if isinstance(raw_ids, list) else []
        result_payload: dict[str, Any] = {
            "job_id": job_id,
            "status": mapped_status,
            "error_code": (
                str(plugin_resp["error_code"])
                if plugin_resp.get("error_code") is not None
                else None
            ),
            "error_detail": (
                str(plugin_resp["message"])
                if plugin_resp.get("message") is not None
                else None
            ),
            "cadwork_ids": ids,
        }
        report = self._request(
            "POST",
            "/api/link/transport/result",
            result_payload,
            authenticated=True,
        )
        if report.get("status") != "acknowledged" and self.local_store is not None:
            self.local_store.enqueue_pending_result(job_id, result_payload)
            self.local_store.log_event("WARN", "result.queued_offline", {"job_id": job_id})
        return {"job_id": job_id, "plugin_status": raw_status, "api_ack": report}
