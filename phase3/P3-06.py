"""P3-06: live file-transport bridge window inside Cadwork 2025 (launched via CADIA_LAUNCHER).

Uses classic Tkinter widgets only (Toplevel when launched from CADIA_LAUNCHER so no
second Tcl interpreter or nested mainloop is created; Tk + mainloop only if run
standalone). Polls ``phase3/transport/live_bridge`` every 200 ms on Cadwork's main
Python thread and executes validated commands through ``cadwork_plugin/src/plugin.py``
and ``RealCadwork`` (including ``visualization_controller.refresh()``).

Blocked by default (CONFIRMATION = ""); requires explicit user approval.
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any


CONFIRMATION = ""
REQUIRED_CONFIRMATION = "P3_06_LIVE_BRIDGE_TESTPYTHON_AUTHORISED"
POLL_INTERVAL_MS = 200
HEARTBEAT_INTERVAL_MS = 1000
CADWORK_VERSION_LABEL = "2025 build 533"

REPO_ROOT = Path(r"D:\Data\VS CODE\CadIA")


def bridge_directory() -> Path:
    configured = os.environ.get("CADIA_BRIDGE_DIR")
    if configured:
        return Path(configured)
    base = REPO_ROOT if REPO_ROOT.exists() else Path(__file__).resolve().parents[1]
    return base / "phase3" / "transport" / "live_bridge"


def _load_module(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger {file_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _replace_with_windows_retry(src: Path, dst: Path, retries: int = 10) -> None:
    for attempt in range(retries):
        try:
            src.replace(dst)
            return
        except PermissionError:
            if attempt + 1 >= retries:
                raise
            time.sleep(0.015)


def ensure_bridge_token(directory: Path) -> str:
    directory.mkdir(parents=True, exist_ok=True)
    token_path = directory / ".bridge_token"
    if token_path.exists():
        existing = token_path.read_text(encoding="ascii").strip()
        if len(existing) >= 32:
            return existing
    token = secrets.token_urlsafe(32)
    tmp = directory / f".bridge_token.{os.getpid()}.tmp"
    tmp.write_text(token, encoding="ascii")
    _replace_with_windows_retry(tmp, token_path)
    return token


def write_bridge_heartbeat(directory: Path, status: str, adapter: Any = None) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    doc_name: str | None = None
    doc_fn = getattr(adapter, "get_3d_file_name", None)
    if callable(doc_fn):
        try:
            doc_name = str(doc_fn())
        except (OSError, RuntimeError, TypeError, ValueError):
            doc_name = None
    payload = {
        "status": status,
        "execution_mode": "CADWORK",
        "cadwork_version": CADWORK_VERSION_LABEL,
        "document_name": doc_name,
        "token_authenticated": True,
        "pid": os.getpid(),
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    tmp_path = directory / f"bridge_status.{os.getpid()}.tmp"
    target = directory / "bridge_status.json"
    try:
        tmp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        _replace_with_windows_retry(tmp_path, target)
    except OSError:
        pass


def process_bridge_directory_once(
    directory: Path,
    plugin_module: Any,
    adapter: Any,
    executed_markers: set[str],
    expected_token: str | None = None,
) -> list[tuple[str, str, str]]:
    """Process pending ``*.request.json`` files once on the caller's thread."""
    directory.mkdir(parents=True, exist_ok=True)
    results: list[tuple[str, str, str]] = []
    for request_path in sorted(directory.glob("*.request.json")):
        message_id = request_path.name.removesuffix(".request.json")
        response_path = directory / f"{message_id}.response.json"
        ack_path = directory / f"{message_id}.ack"
        if response_path.exists() or ack_path.exists():
            continue
        try:
            raw_request = request_path.read_text(encoding="utf-8")
            parsed_req = json.loads(raw_request)
        except (OSError, json.JSONDecodeError):
            continue
        action = str(parsed_req.get("action", "inconnu")) if isinstance(parsed_req, dict) else "invalide"
        raw_response = plugin_module.process_command(
            raw_request,
            adapter,
            executed_markers,
            expected_token=expected_token,
        )
        parsed_resp = json.loads(raw_response)
        status = str(parsed_resp.get("status", "error"))
        if isinstance(parsed_req, dict):
            key = parsed_req.get("idempotency_key")
            if isinstance(key, str) and status in ("success", "succeeded"):
                executed_markers.add(key)
        tmp_resp = directory / f"{message_id}.response.tmp"
        tmp_resp.write_text(raw_response, encoding="utf-8")
        _replace_with_windows_retry(tmp_resp, response_path)
        results.append((message_id, action, status))
    return results


class CadworkLiveBridgeWindow:
    """Classic-Tkinter live listener window (no ttk, no modal messagebox)."""

    def __init__(
        self,
        window: Any,
        directory: Path,
        plugin_module: Any,
        adapter: Any,
        owns_mainloop: bool,
    ) -> None:
        import tkinter as tk_mod

        self._tk = tk_mod
        self.window = window
        self.directory = directory
        self.plugin_module = plugin_module
        self.adapter = adapter
        self.owns_mainloop = owns_mainloop
        self.executed_markers: set[str] = set()
        self.bridge_token = ensure_bridge_token(self.directory)
        self._poll_after_id: str | None = None
        self._hb_after_id: str | None = None
        self._closed = False
        self._processed_count = 0

        self.window.title("CadIA - Pont temps réel Cadwork 2025")
        self.window.geometry("620x360")
        self.window.protocol("WM_DELETE_WINDOW", self.close)

        tk_mod.Label(
            window,
            text=(
                "Pont CadIA actif : écoute les demandes approuvées depuis CadIA Studio Web.\n"
                "Laissez cette fenêtre ouverte pendant l'utilisation du Studio."
            ),
            anchor="w",
            justify="left",
            padx=12,
            pady=8,
        ).pack(fill="x")

        tk_mod.Label(
            window,
            text=f"Dossier d'échange : {directory}",
            anchor="w",
            padx=12,
        ).pack(fill="x")

        bar = tk_mod.Frame(window, padx=12, pady=6)
        bar.pack(fill="x")
        self.status_label = tk_mod.Label(bar, text="État : EN ÉCOUTE (0 commande traitée)", anchor="w")
        self.status_label.pack(side="left")
        tk_mod.Button(bar, text="Arrêter l'écoute", command=self.close, padx=10).pack(side="right")

        log_frame = tk_mod.Frame(window, padx=12, pady=6)
        log_frame.pack(fill="both", expand=True)
        scroll = tk_mod.Scrollbar(log_frame, orient="vertical")
        self.log_text = tk_mod.Text(log_frame, height=12, wrap="word", yscrollcommand=scroll.set)
        scroll.configure(command=self.log_text.yview)
        self.log_text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.log_text.configure(state="disabled")

        write_bridge_heartbeat(self.directory, "listening", self.adapter)
        self._append_log("Pont démarré (canal authentifié par jeton local) : prêt pour Studio Web.\n")
        self._schedule_poll()
        self._schedule_heartbeat()

    def _append_log(self, line: str) -> None:
        if self._closed:
            return
        try:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", line)
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        except self._tk.TclError:
            pass

    def _schedule_poll(self) -> None:
        if self._closed:
            return
        try:
            self._poll_after_id = self.window.after(POLL_INTERVAL_MS, self._poll_step)
        except self._tk.TclError:
            self._poll_after_id = None

    def _schedule_heartbeat(self) -> None:
        if self._closed:
            return
        try:
            self._hb_after_id = self.window.after(HEARTBEAT_INTERVAL_MS, self._heartbeat_step)
        except self._tk.TclError:
            self._hb_after_id = None

    def _heartbeat_step(self) -> None:
        self._hb_after_id = None
        if self._closed:
            return
        try:
            write_bridge_heartbeat(self.directory, "listening", self.adapter)
        except OSError:
            pass
        self._schedule_heartbeat()

    def _poll_step(self) -> None:
        self._poll_after_id = None
        if self._closed:
            return
        handled = process_bridge_directory_once(
            self.directory,
            self.plugin_module,
            self.adapter,
            self.executed_markers,
            expected_token=self.bridge_token,
        )
        for message_id, action, status in handled:
            self._processed_count += 1
            now_str = datetime.datetime.now().strftime("%H:%M:%S")
            self._append_log(f"[{now_str}] {action} ({message_id[:8]}…) -> {status}\n")
            try:
                self.status_label.configure(
                    text=f"État : EN ÉCOUTE ({self._processed_count} commande(s) traitée(s))"
                )
            except self._tk.TclError:
                pass
        self._schedule_poll()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for after_id in (self._poll_after_id, self._hb_after_id):
            if after_id is not None:
                try:
                    self.window.after_cancel(after_id)
                except self._tk.TclError:
                    pass
        self._poll_after_id = None
        self._hb_after_id = None
        try:
            write_bridge_heartbeat(self.directory, "stopped", self.adapter)
        except OSError:
            pass
        if self.owns_mainloop:
            try:
                self.window.quit()
            except self._tk.TclError:
                pass
        else:
            try:
                self.window.destroy()
            except self._tk.TclError:
                pass


_ACTIVE_BRIDGE: CadworkLiveBridgeWindow | None = None


def main() -> None:
    global _ACTIVE_BRIDGE
    print("P3-06: pont temps reel Studio Web <-> Cadwork 2025.")
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUE: accord explicite requis avant ouverture du pont temps reel.")
        return

    import tkinter as tk_mod

    base = REPO_ROOT if REPO_ROOT.exists() else Path(__file__).resolve().parents[1]
    plugin_dir = base / "cadwork_plugin" / "src"
    plugin_mod = _load_module("cadia_plugin_p3_06", plugin_dir / "plugin.py")
    real_adapter_mod = _load_module("cadia_real_adapter_p3_06", plugin_dir / "real_adapter.py")
    adapter = real_adapter_mod.RealCadwork()
    directory = bridge_directory()

    if _ACTIVE_BRIDGE is not None and not _ACTIVE_BRIDGE._closed:
        print("Pont P3-06 deja actif.")
        return

    existing_root = getattr(tk_mod, "_default_root", None)
    if existing_root is not None:
        top = tk_mod.Toplevel(existing_root)
        _ACTIVE_BRIDGE = CadworkLiveBridgeWindow(
            top,
            directory,
            plugin_mod,
            adapter,
            owns_mainloop=False,
        )
        print("Fenetre P3-06 ouverte en parallele de CADIA_LAUNCHER. Dossier:", directory)
        return

    root = tk_mod.Tk()
    bridge = CadworkLiveBridgeWindow(
        root,
        directory,
        plugin_mod,
        adapter,
        owns_mainloop=True,
    )
    _ACTIVE_BRIDGE = bridge
    try:
        print("Fenetre P3-06 ouverte (mode autonome). Dossier:", directory)
        root.mainloop()
    finally:
        bridge.close()
        try:
            root.destroy()
        except tk_mod.TclError:
            pass


if __name__ == "__main__":
    main()
