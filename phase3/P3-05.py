"""P3-05: controlled Cadwork 2025 verification of Plugin snapshot, marker idempotence, and rollback.

Executed via CADIA_LAUNCHER without installing a new plugin in API.x64.
Blocked by default (CONFIRMATION = ""); each action requires explicit user approval.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any


CONFIRMATION = ""
ACTION = "SNAPSHOT"  # "SNAPSHOT" | "CREER_MARQUER_IDEMPOTENT" | "ANNULER_MARQUEUR"
MARKER_ATTRIBUTE = 2
MARKER_VALUE = "cadia:p3-05:op-1"

REQUIRED_CONFIRMATIONS = {
    "SNAPSHOT": "P3_05_SNAPSHOT_READ_ONLY_AUTHORISED",
    "CREER_MARQUER_IDEMPOTENT": "P3_05_CREATE_MARK_IDEMPOTENT_TESTPYTHON_AUTHORISED",
    "ANNULER_MARQUEUR": "P3_05_ROLLBACK_TESTPYTHON_AUTHORISED",
}

REPO_ROOT = Path(r"D:\Data\VS CODE\CadIA")
TRANSPORT_DIR = REPO_ROOT / "phase3" / "transport"
BEAM_PARAMETERS: dict[str, Any] = {
    "width": 200.0,
    "height": 400.0,
    "p1": {"x": 0.0, "y": 0.0, "z": 0.0},
    "p2": {"x": 0.0, "y": 3000.0, "z": 0.0},
    "p3": {"x": 0.0, "y": 0.0, "z": 100.0},
}


def _load_module(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger {file_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    print(f"P3-05: essai controle Plugin + RealCadwork (ACTION={ACTION!r}).")
    expected_token = REQUIRED_CONFIRMATIONS.get(ACTION)
    if expected_token is None:
        print(f"BLOQUE: action P3-05 inconnue: {ACTION!r}")
        return
    if CONFIRMATION != expected_token:
        print("BLOQUE: accord explicite requis avant execution dans Cadwork.")
        return

    plugin_dir = (
        REPO_ROOT / "cadwork_plugin" / "src"
        if REPO_ROOT.exists()
        else Path(__file__).resolve().parents[1] / "cadwork_plugin" / "src"
    )
    plugin = _load_module("cadia_plugin_p3_05", plugin_dir / "plugin.py")
    real_adapter_mod = _load_module("cadia_real_adapter_p3_05", plugin_dir / "real_adapter.py")
    adapter = real_adapter_mod.RealCadwork()

    TRANSPORT_DIR.mkdir(parents=True, exist_ok=True)

    if ACTION == "SNAPSHOT":
        raw = plugin.process_command(
            json.dumps({"protocol_version": "3.0.0", "action": "read_snapshot"}),
            adapter=adapter,
        )
        parsed = json.loads(raw)
        out_path = TRANSPORT_DIR / "P3-05.snapshot.response.json"
        out_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
        print("REPONSE SNAPSHOT ECRITE:", out_path)
        print(json.dumps(parsed, ensure_ascii=False))
        return

    if ACTION == "CREER_MARQUER_IDEMPOTENT":
        snap_before = json.loads(
            plugin.process_command(
                json.dumps({"protocol_version": "3.0.0", "action": "read_snapshot"}),
                adapter=adapter,
            )
        )
        out_path = TRANSPORT_DIR / "P3-05.create.response.json"
        if snap_before.get("status") != "ok":
            out_path.write_text(
                json.dumps({"status": "blocked", "reason": "snapshot_error", "snapshot_before": snap_before}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print("ERREUR SNAPSHOT INITIAL:", snap_before)
            return
        if snap_before.get("element_count", -1) != 0:
            out_path.write_text(
                json.dumps({"status": "blocked", "reason": "non_empty_file", "snapshot_before": snap_before}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(
                "BLOQUE: TestPython.3d doit etre vide avant P3-05 creation; IDs presents:",
                snap_before.get("identifiable_ids"),
            )
            return

        create_cmd = {
            "protocol_version": "3.0.0",
            "action": "execute_plan",
            "idempotency_key": "p3-05:op-1",
            "marker": MARKER_VALUE,
            "marker_attribute": MARKER_ATTRIBUTE,
            "expected_snapshot_hash": snap_before["snapshot_hash"],
            "expected_plan_hash": "p3-05-plan-hash",
            "plan": {
                "plan_id": "p3-05",
                "plan_hash": "p3-05-plan-hash",
                "status": "approved",
                "approval": {"signature": "p3-05-authorised-local-test"},
            },
            "creation_result": {
                "status": "success",
                "action": "create_rectangular_beam_points",
                "parameters": BEAM_PARAMETERS,
            },
        }
        first_resp = json.loads(
            plugin.process_command(json.dumps(create_cmd, ensure_ascii=False), adapter=adapter)
        )
        second_resp = json.loads(
            plugin.process_command(json.dumps(create_cmd, ensure_ascii=False), adapter=adapter)
        )
        snap_after = json.loads(
            plugin.process_command(
                json.dumps({"protocol_version": "3.0.0", "action": "read_snapshot"}),
                adapter=adapter,
            )
        )
        summary = {
            "snapshot_before": snap_before,
            "first_execution": first_resp,
            "replay_execution": second_resp,
            "snapshot_after": snap_after,
        }
        out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print("REPONSE CREATION/IDEMPOTENCE ECRITE:", out_path)
        print(json.dumps(summary, ensure_ascii=False))
        return

    if ACTION == "ANNULER_MARQUEUR":
        rollback_cmd = {
            "protocol_version": "3.0.0",
            "action": "rollback_plan",
            "confirm_delete": True,
            "force_modified": False,
            "marker": MARKER_VALUE,
            "marker_attribute": MARKER_ATTRIBUTE,
            "expected_parameters": BEAM_PARAMETERS,
        }
        rollback_resp = json.loads(
            plugin.process_command(json.dumps(rollback_cmd, ensure_ascii=False), adapter=adapter)
        )
        out_path = TRANSPORT_DIR / "P3-05.rollback.response.json"
        out_path.write_text(
            json.dumps(rollback_resp, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print("REPONSE ROLLBACK ECRITE:", out_path)
        print(json.dumps(rollback_resp, ensure_ascii=False))


if __name__ == "__main__":
    main()
