"""CadIA Link: local session agent using only the Python standard library."""

import json
import urllib.error
import urllib.request
from typing import Any


class CadIALink:
    def __init__(
        self,
        api_base_url: str = "http://127.0.0.1:8000",
        link_version: str = "0.1.0",
    ) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.link_version = link_version
        self.paired = False
        self.link_token: str | None = None
        self.device_id: str | None = None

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
            return {
                "status": "error",
                "error_code": str(detail.get("detail", {}).get("error_code", "E_LINK_HTTP_ERROR")),
                "message": str(detail.get("detail", {}).get("message", detail)),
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
        cleaned = "".join(character for character in device_id.strip() if character.isalnum() or character in "-_")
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
        result = self._request(
            "POST",
            "/api/link/hello",
            {
                "protocol_version": "3.0.0",
                "link_version": self.link_version,
                "cadwork_version": cadwork_version[:128],
                "embedded_python": embedded_python[:128],
                "device_id": self.device_id,
                "capabilities": capabilities or ["read_selection", "create_beam", "delete_marked_elements"],
            },
            authenticated=True,
        )
        return result
