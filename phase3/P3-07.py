"""P3-07: real Cadwork 2025 verification of document lock, failure scenarios, and reconciliation.

Verifies in one controlled pass via CADIA_LAUNCHER (leaving the model empty at the end):
1. ``utility_controller.get_3d_file_name()``, ``get_3d_file_path()``, ``api_autostart(..., -1)``.
2. Shared Link<->Plugin token rejection (``E_LINK_NOT_PAIRED``).
3. Wrong open document rejection (``E_DOCUMENT_MISMATCH``) before any modification.
4. Expired approval (``E_APPROVAL_EXPIRED``) and altered plan hash (``E_PLAN_HASH_MISMATCH``).
5. Modified model snapshot suspension (``E_MODEL_CHANGED``).
6. Post-cut ``reconcile_plan`` recovery by marker without duplication, followed by ``rollback_plan``
   returning the test document to 0 elements.

Blocked by default (CONFIRMATION = ""); requires explicit user approval.
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import secrets
from pathlib import Path
from typing import Any


CONFIRMATION = ""
REQUIRED_CONFIRMATION = "P3_07_FULL_RESERVES_TESTPYTHON_AUTHORISED"
MARKER_ATTRIBUTE = 2
MARKER_VALUE = "cadia:p3-07:op-1"

REPO_ROOT = Path(r"D:\Data\VS CODE\CadIA")
RESPONSE_PATH = REPO_ROOT / "phase3" / "transport" / "P3-07.response.json"
BEAM_PARAMETERS: dict[str, Any] = {
    "width": 200.0,
    "height": 400.0,
    "p1": {"x": 0.0, "y": 0.0, "z": 0.0},
    "p2": {"x": 4000.0, "y": 0.0, "z": 0.0},
    "p3": {"x": 0.0, "y": 200.0, "z": 0.0},
}


def _load_module(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger {file_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    print("P3-07: verification reelle complete des reserves Phase 3 dans Cadwork 2025.")
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUE: accord explicite requis avant execution dans Cadwork.")
        return

    base = REPO_ROOT if REPO_ROOT.exists() else Path(__file__).resolve().parents[1]
    plugin_dir = base / "cadwork_plugin" / "src"
    plugin = _load_module("cadia_plugin_p3_07", plugin_dir / "plugin.py")
    real_adapter_mod = _load_module("cadia_real_adapter_p3_07", plugin_dir / "real_adapter.py")
    adapter = real_adapter_mod.RealCadwork()
    RESPONSE_PATH.parent.mkdir(parents=True, exist_ok=True)

    # 1. Lecture utility_controller (nom du fichier .3d, chemin, interrogation autostart lecture seule)
    file_name = adapter.get_3d_file_name()
    file_path = adapter.get_3d_file_path()
    autostart_state = adapter.check_autostart("CADIA_LAUNCHER")

    shared_token = secrets.token_urlsafe(32)

    snap_initial = json.loads(
        plugin.process_command(
            json.dumps({
                "bridge_token": shared_token,
                "protocol_version": "3.0.0",
                "action": "read_snapshot",
            }),
            adapter=adapter,
            expected_token=shared_token,
        )
    )
    if snap_initial.get("status") != "ok" or snap_initial.get("element_count", -1) != 0:
        summary_blocked = {
            "status": "blocked",
            "reason": "non_empty_or_snapshot_error",
            "document_name": file_name,
            "snapshot_initial": snap_initial,
        }
        RESPONSE_PATH.write_text(
            json.dumps(summary_blocked, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print("BLOQUE: le document de test doit etre vide avant P3-07:", snap_initial)
        return

    def _base_exec_cmd() -> dict[str, Any]:
        future = (
            datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=15)
        ).isoformat()
        return {
            "bridge_token": shared_token,
            "protocol_version": "3.0.0",
            "action": "execute_plan",
            "idempotency_key": "p3-07:op-1",
            "marker": MARKER_VALUE,
            "marker_attribute": MARKER_ATTRIBUTE,
            "expected_document": file_name,
            "expected_snapshot_hash": snap_initial["snapshot_hash"],
            "expected_plan_hash": "p3-07-hash-ok",
            "plan": {
                "plan_id": "p3-07",
                "plan_hash": "p3-07-hash-ok",
                "status": "approved",
                "approval": {
                    "signature": "p3-07-hmac",
                    "expires_at": future,
                },
            },
            "creation_result": {
                "status": "success",
                "action": "create_rectangular_beam_points",
                "parameters": BEAM_PARAMETERS,
            },
        }

    # 2. Refus jeton partagé invalide (E_LINK_NOT_PAIRED)
    bad_token_cmd = _base_exec_cmd()
    bad_token_cmd["bridge_token"] = "jeton-intrus"
    res_bad_token = json.loads(
        plugin.process_command(
            json.dumps(bad_token_cmd),
            adapter=adapter,
            expected_token=shared_token,
        )
    )

    # 3. Refus mauvais fichier ouvert (E_DOCUMENT_MISMATCH)
    wrong_doc_cmd = _base_exec_cmd()
    wrong_doc_cmd["expected_document"] = "AutreProjetClient_Interdit.3d"
    res_wrong_doc = json.loads(
        plugin.process_command(
            json.dumps(wrong_doc_cmd),
            adapter=adapter,
            expected_token=shared_token,
        )
    )

    # 4. Refus approbation expirée (E_APPROVAL_EXPIRED) & hash modifié (E_PLAN_HASH_MISMATCH)
    expired_cmd = _base_exec_cmd()
    expired_cmd["plan"]["approval"]["expires_at"] = (
        datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=2)
    ).isoformat()
    res_expired = json.loads(
        plugin.process_command(
            json.dumps(expired_cmd),
            adapter=adapter,
            expected_token=shared_token,
        )
    )

    tampered_cmd = _base_exec_cmd()
    tampered_cmd["plan"]["plan_hash"] = "hash-modifie-apres-approbation"
    res_tampered = json.loads(
        plugin.process_command(
            json.dumps(tampered_cmd),
            adapter=adapter,
            expected_token=shared_token,
        )
    )

    # 5. Refus modèle modifié depuis la planification (E_MODEL_CHANGED)
    changed_model_cmd = _base_exec_cmd()
    changed_model_cmd["expected_snapshot_hash"] = "sha256:" + ("0" * 64)
    res_model_changed = json.loads(
        plugin.process_command(
            json.dumps(changed_model_cmd),
            adapter=adapter,
            expected_token=shared_token,
        )
    )

    # Vérifie qu'aucune des 5 tentatives refusées n'a créé d'élément dans Cadwork
    ids_after_refusals = adapter.get_all_identifiable_element_ids()

    # 6. Création valide -> Réconciliation après coupure simulée -> Annulation propre
    valid_cmd = _base_exec_cmd()
    res_created = json.loads(
        plugin.process_command(
            json.dumps(valid_cmd),
            adapter=adapter,
            expected_token=shared_token,
        )
    )

    reconcile_cmd = {
        "bridge_token": shared_token,
        "protocol_version": "3.0.0",
        "action": "reconcile_plan",
        "marker": MARKER_VALUE,
        "marker_attribute": MARKER_ATTRIBUTE,
        "expected_parameters": BEAM_PARAMETERS,
    }
    res_reconciled = json.loads(
        plugin.process_command(
            json.dumps(reconcile_cmd),
            adapter=adapter,
            expected_token=shared_token,
        )
    )

    rollback_cmd = {
        "bridge_token": shared_token,
        "protocol_version": "3.0.0",
        "action": "rollback_plan",
        "confirm_delete": True,
        "force_modified": False,
        "expected_document": file_name,
        "marker": MARKER_VALUE,
        "marker_attribute": MARKER_ATTRIBUTE,
        "expected_parameters": BEAM_PARAMETERS,
    }
    res_rollback = json.loads(
        plugin.process_command(
            json.dumps(rollback_cmd),
            adapter=adapter,
            expected_token=shared_token,
        )
    )

    snap_final = json.loads(
        plugin.process_command(
            json.dumps({
                "bridge_token": shared_token,
                "protocol_version": "3.0.0",
                "action": "read_snapshot",
            }),
            adapter=adapter,
            expected_token=shared_token,
        )
    )

    summary = {
        "status": "ok",
        "utility_controller": {
            "document_name": file_name,
            "path_non_empty": bool(file_path),
            "path_ends_with_document_name": (
                bool(file_name) and file_path.lower().endswith(file_name.lower())
            ),
            "launcher_autostart_query": autostart_state,
        },
        "refusals_before_creation": {
            "bad_token_error": res_bad_token.get("error_code"),
            "wrong_document_error": res_wrong_doc.get("error_code"),
            "expired_approval_error": res_expired.get("error_code"),
            "tampered_hash_error": res_tampered.get("error_code"),
            "model_changed_error": res_model_changed.get("error_code"),
            "identifiable_ids_after_refusals": ids_after_refusals,
        },
        "create_reconcile_rollback": {
            "created": res_created,
            "reconciled": res_reconciled,
            "rolled_back": res_rollback,
            "final_snapshot": snap_final,
        },
    }
    RESPONSE_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("REPONSE P3-07 ECRITE:", RESPONSE_PATH)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
