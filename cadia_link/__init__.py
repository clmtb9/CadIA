"""CadIA Link: local session agent using only the Python standard library."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from cadia_link.transport import (
    FilePluginTransport,
    TransportError,
    ensure_shared_bridge_token,
)


SUPPORTED_CADWORK_PREFIXES = ("2025", "unknown")


class CadIALink:
    def __init__(
        self,
        api_base_url: str = "http://127.0.0.1:8000",
        link_version: str = "0.2.0",
    ) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.link_version = link_version
        self.paired = False
        self.link_token: str | None = None
        self.device_id: str | None = None
        self.capabilities: list[str] = []

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        authenticated: bool = False,
    ) -> dict[str, Any]:
        headers = {"Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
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
            with urllib.request.urlopen(request, timeout=5) as response:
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
                "message": f"API locale inaccessible: {exc.reason}",
            }

    def check_health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def pair(self, device_id: str) -> dict[str, Any]:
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
        result = self._request("POST", "/api/link/pair", {"device_id": cleaned[:128]})
        if result.get("status") == "paired":
            self.link_token = result.get("link_token")
            self.device_id = cleaned[:128]
            self.paired = bool(self.link_token)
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
        return result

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
    ) -> dict[str, Any]:
        """Pull one queued job from the API, forward it to the local Plugin, and report back."""
        pulled = self._request("GET", "/api/link/transport/pull", authenticated=True)
        if pulled.get("status") != "sent":
            return pulled
        job_id = str(pulled["job_id"])
        command = pulled.get("command")
        if not isinstance(command, dict):
            return self._request(
                "POST",
                "/api/link/transport/result",
                {
                    "job_id": job_id,
                    "status": "failed",
                    "error_code": "E_PARAM_OUT_OF_RANGE",
                    "error_detail": "Commande reçue invalide.",
                    "cadwork_ids": [],
                },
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
        report = self._request(
            "POST",
            "/api/link/transport/result",
            {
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
            },
            authenticated=True,
        )
        return {"job_id": job_id, "plugin_status": raw_status, "api_ack": report}
