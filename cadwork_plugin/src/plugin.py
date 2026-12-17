"""CadIA Plugin protocol for Cadwork 2025.

Standard library only. This module does not call CwAPI3D unless an explicit
adapter is injected by the test host or by an authorised Cadwork entry point.
"""

from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import math
import sys
from typing import Any, Iterable


PLUGIN_VERSION = "0.3.0"
PROTOCOL_VERSION = "3.0.0"
MAX_PAYLOAD_BYTES = 256 * 1024
GEOMETRY_TOLERANCE_MM = 0.01
AXIS_TOLERANCE = 0.0005
SUPPORTED_ACTIONS = {
    "hello",
    "read_snapshot",
    "execute_plan",
    "reconcile_plan",
    "rollback_plan",
    "delete_elements",
}


def log_message(message: str) -> None:
    print(f"[CadIA Plugin] {message}")


def _adapter_mode(adapter: Any) -> str:
    if adapter is None:
        return "SIMULATION"
    return str(getattr(adapter, "execution_mode", "SIMULATION"))


def _error(code: str, message: str, adapter: Any = None, **extra: Any) -> str:
    payload: dict[str, Any] = {
        "status": "error",
        "error_code": code,
        "message": message,
        "execution_mode": _adapter_mode(adapter),
    }
    payload.update(extra)
    return json.dumps(payload, ensure_ascii=False)


def _supports_readback(adapter: Any) -> bool:
    required = (
        "get_all_identifiable_element_ids",
        "get_width",
        "get_height",
        "get_length",
        "get_p1",
        "get_xl",
    )
    return adapter is not None and all(callable(getattr(adapter, name, None)) for name in required)


def _supports_markers(adapter: Any) -> bool:
    required = ("get_all_identifiable_element_ids", "get_user_attribute", "set_user_attribute")
    return adapter is not None and all(callable(getattr(adapter, name, None)) for name in required)


def read_element_geometry(adapter: Any, element_id: int) -> dict[str, Any]:
    width = float(adapter.get_width(element_id))
    height = float(adapter.get_height(element_id))
    length = float(adapter.get_length(element_id))
    p1 = adapter.get_p1(element_id)
    xl = adapter.get_xl(element_id)
    coords = (width, height, length, float(p1.x), float(p1.y), float(p1.z), float(xl.x), float(xl.y), float(xl.z))
    if not all(math.isfinite(val) for val in coords):
        raise ValueError(f"Géométrie non finie relue pour l'élément {element_id}.")
    return {
        "element_id": int(element_id),
        "width": width,
        "height": height,
        "length": length,
        "p1": [float(p1.x), float(p1.y), float(p1.z)],
        "xl": [float(xl.x), float(xl.y), float(xl.z)],
    }


def compute_model_snapshot(adapter: Any) -> dict[str, Any]:
    """Compute a deterministic read-only fingerprint without touching GUIDs."""
    identifiable_ids = sorted(int(eid) for eid in adapter.get_all_identifiable_element_ids())
    entries: list[dict[str, Any]] = []
    for eid in identifiable_ids:
        geom = read_element_geometry(adapter, eid)
        entries.append({
            "id": eid,
            "w": round(geom["width"], 2),
            "h": round(geom["height"], 2),
            "l": round(geom["length"], 2),
            "p1": [round(coord, 2) for coord in geom["p1"]],
            "xl": [round(comp, 4) for comp in geom["xl"]],
        })
    canonical = json.dumps(
        {"elements": entries},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    result: dict[str, Any] = {
        "snapshot_hash": f"sha256:{digest}",
        "element_count": len(identifiable_ids),
        "identifiable_ids": identifiable_ids,
    }
    doc_fn = getattr(adapter, "get_3d_file_name", None)
    if callable(doc_fn):
        try:
            result["document_name"] = str(doc_fn())
        except (OSError, RuntimeError, TypeError, ValueError):
            result["document_name"] = None
    path_fn = getattr(adapter, "get_3d_file_path", None)
    if callable(path_fn):
        try:
            result["document_path"] = str(path_fn())
        except (OSError, RuntimeError, TypeError, ValueError):
            result["document_path"] = None
    return result


def _validate_beam_parameters(params: Any) -> tuple[bool, str, dict[str, Any]]:
    if not isinstance(params, dict):
        return False, "Paramètres de poutre absents ou invalides.", {}
    try:
        width = float(params["width"])
        height = float(params["height"])
        p1 = params["p1"]
        p2 = params["p2"]
        p3 = params["p3"]
        p1_vec = (float(p1["x"]), float(p1["y"]), float(p1["z"]))
        p2_vec = (float(p2["x"]), float(p2["y"]), float(p2["z"]))
        p3_vec = (float(p3["x"]), float(p3["y"]), float(p3["z"]))
    except (KeyError, TypeError, ValueError):
        return False, "Paramètres géométriques incomplets ou non numériques.", {}

    values = (width, height, *p1_vec, *p2_vec, *p3_vec)
    if not all(math.isfinite(val) for val in values):
        return False, "Valeurs NaN ou infinies interdites.", {}
    if width <= GEOMETRY_TOLERANCE_MM or height <= GEOMETRY_TOLERANCE_MM:
        return False, "Largeur et hauteur doivent être strictement positives (> 0,01 mm).", {}
    if width > 1_000_000_000 or height > 1_000_000_000:
        return False, "Dimensions hors bornes.", {}

    dx = p2_vec[0] - p1_vec[0]
    dy = p2_vec[1] - p1_vec[1]
    dz = p2_vec[2] - p1_vec[2]
    length = math.hypot(dx, dy, dz)
    if length <= GEOMETRY_TOLERANCE_MM:
        return False, "Longueur de poutre nulle ou trop courte (<= 0,01 mm).", {}

    ux, uy, uz = dx / length, dy / length, dz / length
    ox, oy, oz = p3_vec[0] - p1_vec[0], p3_vec[1] - p1_vec[1], p3_vec[2] - p1_vec[2]
    cross = (
        oy * uz - oz * uy,
        oz * ux - ox * uz,
        ox * uy - oy * ux,
    )
    if math.hypot(*cross) <= 1e-6:
        return False, "Point d'orientation p3 colinéaire avec l'axe p1-p2.", {}

    return True, "", {
        "width": width,
        "height": height,
        "length": length,
        "p1": list(p1_vec),
        "xl": [ux, uy, uz],
    }


def geometry_matches_beam(
    geometry: dict[str, Any],
    expected: dict[str, Any],
    tolerance_mm: float = GEOMETRY_TOLERANCE_MM,
) -> bool:
    if abs(float(geometry["width"]) - float(expected["width"])) > tolerance_mm:
        return False
    if abs(float(geometry["height"]) - float(expected["height"])) > tolerance_mm:
        return False
    if abs(float(geometry["length"]) - float(expected["length"])) > tolerance_mm:
        return False
    for actual_c, expected_c in zip(geometry["p1"], expected["p1"]):
        if abs(float(actual_c) - float(expected_c)) > tolerance_mm:
            return False
    for actual_u, expected_u in zip(geometry["xl"], expected["xl"]):
        if abs(float(actual_u) - float(expected_u)) > AXIS_TOLERANCE:
            return False
    return True


def find_elements_by_marker(
    adapter: Any,
    marker: str,
    marker_attribute: int,
) -> list[int]:
    matches: list[int] = []
    for eid in adapter.get_all_identifiable_element_ids():
        if adapter.get_user_attribute(eid, marker_attribute) == marker:
            matches.append(int(eid))
    return matches


def find_elements_by_marker_prefix(
    adapter: Any,
    marker_prefix: str,
    marker_attribute: int,
) -> list[int]:
    matches: list[int] = []
    for eid in adapter.get_all_identifiable_element_ids():
        val = adapter.get_user_attribute(eid, marker_attribute)
        if isinstance(val, str) and val.startswith(marker_prefix):
            matches.append(int(eid))
    return matches


def _check_document_match(command: dict[str, Any], adapter: Any) -> str | None:
    expected_doc = command.get("expected_document")
    if expected_doc is None:
        return None
    if not isinstance(expected_doc, str) or not expected_doc.strip():
        return _error("E_PARAM_OUT_OF_RANGE", "expected_document invalide.", adapter)
    doc_fn = getattr(adapter, "get_3d_file_name", None)
    if not callable(doc_fn):
        return None
    actual_doc = str(doc_fn())
    if actual_doc.strip().lower() != expected_doc.strip().lower():
        return _error(
            "E_DOCUMENT_MISMATCH",
            f"Document Cadwork ouvert ({actual_doc!r}) différent du document attendu ({expected_doc!r}).",
            adapter,
            expected_document=expected_doc,
            actual_document=actual_doc,
        )
    return None
def _check_approval_expiry(approval: dict[str, Any], adapter: Any) -> str | None:
    expires_raw = approval.get("expires_at")
    if expires_raw is None:
        return None
    if not isinstance(expires_raw, str) or not expires_raw.strip():
        return _error("E_APPROVAL_INVALID", "Date d'expiration d'approbation invalide.", adapter)
    try:
        normalized = expires_raw.replace("Z", "+00:00")
        expires_at = datetime.datetime.fromisoformat(normalized)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return _error("E_APPROVAL_INVALID", "Format expires_at invalide.", adapter)
    if datetime.datetime.now(datetime.timezone.utc) >= expires_at:
        return _error("E_APPROVAL_EXPIRED", "L'approbation du plan a expiré.", adapter)
    return None


def _validate_marker_attribute(raw_attr: Any) -> int | None:
    if raw_attr is None:
        return None
    if type(raw_attr) is not int or not (1 <= raw_attr <= 100):
        return -1
    return raw_attr


def process_command(
    command_json_str: str,
    adapter: Any = None,
    executed_markers: Iterable[str] | None = None,
    expected_token: str | None = None,
) -> str:
    if not isinstance(command_json_str, str):
        return _error("E_PARAM_OUT_OF_RANGE", "La commande doit être une chaîne JSON.", adapter)
    if len(command_json_str.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        return _error("E_PAYLOAD_TOO_LARGE", "Commande supérieure à 256 Ko.", adapter)

    try:
        command = json.loads(command_json_str)
    except json.JSONDecodeError:
        return _error("E_AI_INVALID_OUTPUT", "Commande JSON invalide.", adapter)
    if not isinstance(command, dict):
        return _error("E_PARAM_OUT_OF_RANGE", "La commande JSON doit être un objet.", adapter)
    if expected_token is not None:
        provided_token = command.get("bridge_token")
        if not isinstance(provided_token, str) or not hmac.compare_digest(
            provided_token, expected_token
        ):
            return _error(
                "E_LINK_NOT_PAIRED",
                "Jeton partagé Link/Plugin absent ou invalide.",
                adapter,
            )
    if command.get("protocol_version") != PROTOCOL_VERSION:
        return _error("E_PLUGIN_PROTOCOL_MISMATCH", "Version du protocole incompatible.", adapter)

    action = command.get("action")
    if action not in SUPPORTED_ACTIONS:
        return _error("E_OPERATION_UNSUPPORTED", "Action non prise en charge.", adapter)

    mode = _adapter_mode(adapter)

    if action == "hello":
        return json.dumps({
            "status": "ok",
            "protocol_version": PROTOCOL_VERSION,
            "plugin_version": PLUGIN_VERSION,
            "python_version": sys.version,
            "capabilities": [
                "read_snapshot",
                "create_beam",
                "reconcile_plan",
                "rollback_plan",
                "delete_elements",
            ],
            "execution_mode": mode,
        }, ensure_ascii=False)

    if action == "read_snapshot":
        if adapter is None or not _supports_readback(adapter):
            return json.dumps({
                "status": "result_unknown",
                "error_code": "E_CADWORK_NOT_CONNECTED",
                "message": "Aucun adaptateur Cadwork avec relecture n'est connecté.",
                "execution_mode": mode,
            }, ensure_ascii=False)
        try:
            snapshot = compute_model_snapshot(adapter)
        except (TypeError, ValueError, RuntimeError) as exc:
            return _error("E_CADWORK_API_ERROR", str(exc), adapter)
        return json.dumps({
            "status": "ok",
            "execution_mode": mode,
            **snapshot,
        }, ensure_ascii=False)

    if action == "reconcile_plan":
        marker_text = command.get("marker")
        marker_attr = _validate_marker_attribute(command.get("marker_attribute", 2))
        if not isinstance(marker_text, str) or not marker_text.startswith("cadia:"):
            return _error("E_PARAM_OUT_OF_RANGE", "Marqueur CadIA valide requis.", adapter)
        if marker_attr is None or marker_attr < 1:
            return _error("E_PARAM_OUT_OF_RANGE", "marker_attribute invalide.", adapter)
        if adapter is None or not (_supports_markers(adapter) and _supports_readback(adapter)):
            return json.dumps({
                "status": "result_unknown",
                "error_code": "E_CADWORK_NOT_CONNECTED",
                "message": "Relecture Cadwork indisponible pour la réconciliation.",
                "execution_mode": mode,
            }, ensure_ascii=False)
        try:
            matches = find_elements_by_marker(adapter, marker_text, marker_attr)
            if not matches:
                return json.dumps({
                    "status": "failed",
                    "error_code": "E_ELEMENT_NOT_FOUND",
                    "message": "Aucun élément portant ce marqueur n'a été trouvé.",
                    "cadwork_ids": [],
                    "reconciled": True,
                    "execution_mode": mode,
                }, ensure_ascii=False)
            if len(matches) > 1:
                return json.dumps({
                    "status": "result_unknown",
                    "error_code": "E_RESULT_UNKNOWN",
                    "message": "Plusieurs éléments portent le même marqueur ; vérification manuelle requise.",
                    "cadwork_ids": matches,
                    "execution_mode": mode,
                }, ensure_ascii=False)
            found_id = matches[0]
            geom = read_element_geometry(adapter, found_id)
            expected_params = command.get("expected_parameters")
            if expected_params is not None:
                ok_geom, err_msg, expected_geom = _validate_beam_parameters(expected_params)
                if not ok_geom:
                    return _error("E_PARAM_OUT_OF_RANGE", err_msg, adapter)
                if not geometry_matches_beam(geom, expected_geom):
                    return json.dumps({
                        "status": "result_unknown",
                        "error_code": "E_RESULT_UNKNOWN",
                        "message": "L'élément marqué existe mais sa géométrie diffère du plan.",
                        "cadwork_ids": [found_id],
                        "observed_geometry": geom,
                        "execution_mode": mode,
                    }, ensure_ascii=False)
            return json.dumps({
                "status": "succeeded",
                "cadwork_ids": [found_id],
                "observed_geometry": geom,
                "reconciled": True,
                "execution_mode": mode,
            }, ensure_ascii=False)
        except (TypeError, ValueError, RuntimeError) as exc:
            return _error("E_CADWORK_API_ERROR", str(exc), adapter)

    if action == "rollback_plan":
        if command.get("confirm_delete") is not True:
            return _error(
                "E_APPROVAL_INVALID",
                "Confirmation explicite confirm_delete=true requise avant suppression.",
                adapter,
            )
        marker_text = command.get("marker")
        marker_prefix = command.get("marker_prefix")
        marker_attr = _validate_marker_attribute(command.get("marker_attribute", 2))
        has_exact = isinstance(marker_text, str) and marker_text.startswith("cadia:")
        has_prefix = isinstance(marker_prefix, str) and marker_prefix.startswith("cadia:")
        if not (has_exact or has_prefix):
            return _error("E_PARAM_OUT_OF_RANGE", "Marqueur CadIA valide requis pour l'annulation.", adapter)
        if marker_attr is None or marker_attr < 1:
            return _error("E_PARAM_OUT_OF_RANGE", "marker_attribute invalide.", adapter)
        if adapter is None or not (_supports_markers(adapter) and _supports_readback(adapter)):
            return json.dumps({
                "status": "result_unknown",
                "error_code": "E_CADWORK_NOT_CONNECTED",
                "message": "Aucun adaptateur Cadwork confirmé n'est installé.",
                "execution_mode": mode,
            }, ensure_ascii=False)
        doc_err = _check_document_match(command, adapter)
        if doc_err is not None:
            return doc_err
        expected_params = command.get("expected_parameters")
        rollback_expected_geom: dict[str, Any] | None = None
        if expected_params is not None:
            ok_geom, err_msg, parsed_geom = _validate_beam_parameters(expected_params)
            if not ok_geom:
                return _error("E_PARAM_OUT_OF_RANGE", err_msg, adapter)
            rollback_expected_geom = parsed_geom

        try:
            if has_prefix and isinstance(marker_prefix, str):
                matches = find_elements_by_marker_prefix(adapter, marker_prefix, marker_attr)
            else:
                assert isinstance(marker_text, str)
                matches = find_elements_by_marker(adapter, marker_text, marker_attr)
            if not matches:
                return _error(
                    "E_ELEMENT_NOT_FOUND",
                    "Aucun élément marqué trouvé pour annuler ce plan.",
                    adapter,
                )
            force_modified = command.get("force_modified") is True
            if rollback_expected_geom is not None and not force_modified:
                modified_ids = [
                    eid
                    for eid in matches
                    if not geometry_matches_beam(
                        read_element_geometry(adapter, eid),
                        rollback_expected_geom,
                    )
                ]
                if modified_ids:
                    return _error(
                        "E_ROLLBACK_PARTIAL",
                        "Pièce modifiée ou déplacée manuellement depuis la création ; "
                        "suppression silencieuse refusée.",
                        adapter,
                        modified_element_ids=modified_ids,
                    )
            adapter.delete_elements(matches)
            refresh_fn = getattr(adapter, "refresh", None)
            if callable(refresh_fn):
                refresh_fn()
            remaining = set(int(eid) for eid in adapter.get_all_identifiable_element_ids())
            still_present = [eid for eid in matches if eid in remaining]
            if still_present:
                return json.dumps({
                    "status": "result_unknown",
                    "error_code": "E_RESULT_UNKNOWN",
                    "message": "Certains IDs restent identifiables après suppression.",
                    "cadwork_ids": still_present,
                    "execution_mode": mode,
                }, ensure_ascii=False)
            snapshot = compute_model_snapshot(adapter)
            return json.dumps({
                "status": "rolled_back",
                "deleted_ids": matches,
                "post_snapshot_hash": snapshot["snapshot_hash"],
                "execution_mode": mode,
            }, ensure_ascii=False)
        except (TypeError, ValueError, RuntimeError) as exc:
            return _error("E_CADWORK_API_ERROR", str(exc), adapter)

    idempotency_key = command.get("idempotency_key")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        return _error("E_PARAM_OUT_OF_RANGE", "idempotency_key requis.", adapter)
    marker_set = set(executed_markers or ())
    if idempotency_key in marker_set:
        return json.dumps({
            "status": "result_unknown",
            "error_code": "E_PLAN_REPLAYED",
            "message": "Opération déjà exécutée ou rejouée.",
            "execution_mode": mode,
        }, ensure_ascii=False)

    if action == "delete_elements":
        element_ids = command.get("element_ids")
        if not isinstance(element_ids, list) or not all(type(item) is int for item in element_ids):
            return _error("E_PARAM_OUT_OF_RANGE", "element_ids doit être une liste d'entiers.", adapter)
        if adapter is None:
            return json.dumps({
                "status": "result_unknown",
                "error_code": "E_CADWORK_NOT_CONNECTED",
                "message": "Aucun adaptateur Cadwork confirmé n'est installé.",
                "execution_mode": mode,
            }, ensure_ascii=False)
        try:
            adapter.delete_elements(element_ids)
            refresh_fn = getattr(adapter, "refresh", None)
            if callable(refresh_fn):
                refresh_fn()
        except (TypeError, ValueError) as exc:
            return _error("E_CADWORK_API_ERROR", str(exc), adapter)
        return json.dumps({
            "status": "success",
            "cadwork_ids": element_ids,
            "execution_mode": mode,
        }, ensure_ascii=False)

    plan = command.get("plan")
    if not isinstance(plan, dict):
        return _error("E_PARAM_OUT_OF_RANGE", "plan requis.", adapter)
    if plan.get("status") != "approved":
        return _error("E_APPROVAL_INVALID", "Le plan n'est pas approuvé.", adapter)
    approval = plan.get("approval")
    if not isinstance(approval, dict):
        return _error("E_APPROVAL_INVALID", "Approbation absente.", adapter)
    if not isinstance(approval.get("signature"), str) or not approval["signature"].strip():
        return _error("E_APPROVAL_INVALID", "Signature absente.", adapter)
    expiry_error = _check_approval_expiry(approval, adapter)
    if expiry_error is not None:
        return expiry_error

    expected_plan_hash = command.get("expected_plan_hash")
    if expected_plan_hash is not None and plan.get("plan_hash") != expected_plan_hash:
        return _error(
            "E_PLAN_HASH_MISMATCH",
            "Le hash du plan ne correspond pas à l'approbation.",
            adapter,
        )

    marker_attr = _validate_marker_attribute(command.get("marker_attribute"))
    if marker_attr == -1:
        return _error(
            "E_PARAM_OUT_OF_RANGE",
            "marker_attribute doit être un entier compris entre 1 et 100.",
            adapter,
        )
    marker_value = command.get("marker")
    if marker_value is not None and (
        not isinstance(marker_value, str) or not marker_value.startswith("cadia:")
    ):
        return _error("E_PARAM_OUT_OF_RANGE", "Format de marqueur CadIA invalide.", adapter)
    if marker_value is None and marker_attr is not None:
        marker_value = f"cadia:{idempotency_key}"

    if adapter is None:
        return json.dumps({
            "status": "result_unknown",
            "error_code": "E_CADWORK_NOT_CONNECTED",
            "message": "Aucun adaptateur Cadwork confirmé n'est installé.",
            "execution_mode": mode,
        }, ensure_ascii=False)

    doc_err = _check_document_match(command, adapter)
    if doc_err is not None:
        return doc_err

    creation_result = command.get("creation_result")
    if not isinstance(creation_result, dict):
        return _error("E_PARAM_OUT_OF_RANGE", "creation_result requis.", adapter)

    expected_geom_check: dict[str, Any] | None = None
    if "parameters" in creation_result:
        ok_geom, err_msg, parsed_geom = _validate_beam_parameters(creation_result.get("parameters"))
        if not ok_geom:
            return _error("E_VALIDATION_FAILED", err_msg, adapter)
        expected_geom_check = parsed_geom

    # Idempotence par marqueur avant vérification d'empreinte ou création (évite tout doublon au renvoi)
    if marker_attr is not None and marker_value is not None and _supports_markers(adapter):
        try:
            existing_matches = find_elements_by_marker(adapter, marker_value, marker_attr)
        except (TypeError, ValueError, RuntimeError) as exc:
            return _error("E_CADWORK_API_ERROR", str(exc), adapter)
        if existing_matches:
            existing_id = existing_matches[0]
            guid = adapter.get_element_cadwork_guid(existing_id)
            return json.dumps({
                "status": "success",
                "cadwork_ids": [existing_id],
                "cadwork_guid": guid,
                "marker": marker_value,
                "reconciled_existing": True,
                "execution_mode": mode,
            }, ensure_ascii=False)

    expected_snapshot_hash = command.get("expected_snapshot_hash") or plan.get("base_snapshot_hash")
    if expected_snapshot_hash is not None and _supports_readback(adapter):
        try:
            live_snapshot = compute_model_snapshot(adapter)
        except (TypeError, ValueError, RuntimeError) as exc:
            return _error("E_CADWORK_API_ERROR", str(exc), adapter)
        if live_snapshot["snapshot_hash"] != expected_snapshot_hash:
            return _error(
                "E_MODEL_CHANGED",
                "Le modèle Cadwork a été modifié depuis la planification ; exécution suspendue.",
                adapter,
                expected_snapshot_hash=expected_snapshot_hash,
                actual_snapshot_hash=live_snapshot["snapshot_hash"],
            )

    try:
        element_id = adapter.execute_plan(creation_result)
        refresh_fn = getattr(adapter, "refresh", None)
        if callable(refresh_fn):
            refresh_fn()
    except (TypeError, ValueError) as exc:
        return _error("E_CADWORK_API_ERROR", str(exc), adapter)
    except NotImplementedError as exc:
        return _error("E_OPERATION_UNSUPPORTED", str(exc), adapter)

    if type(element_id) is not int or element_id <= 0:
        return json.dumps({
            "status": "result_unknown",
            "error_code": "E_RESULT_UNKNOWN",
            "message": "Identifiant retourné par Cadwork invalide ; ne pas relancer sans réconciliation.",
            "execution_mode": mode,
        }, ensure_ascii=False)

    post_snapshot_hash: str | None = None
    if _supports_readback(adapter):
        try:
            identifiable_after = adapter.get_all_identifiable_element_ids()
            if element_id not in identifiable_after:
                return json.dumps({
                    "status": "result_unknown",
                    "error_code": "E_RESULT_UNKNOWN",
                    "message": "ID créé absent des éléments identifiables à la relecture.",
                    "cadwork_ids": [element_id],
                    "execution_mode": mode,
                }, ensure_ascii=False)
            observed = read_element_geometry(adapter, element_id)
            if expected_geom_check is not None and not geometry_matches_beam(
                observed, expected_geom_check
            ):
                return json.dumps({
                    "status": "result_unknown",
                    "error_code": "E_CADWORK_API_ERROR",
                    "message": "Écart géométrique détecté lors de la relecture après création.",
                    "cadwork_ids": [element_id],
                    "observed_geometry": observed,
                    "execution_mode": mode,
                }, ensure_ascii=False)
        except (TypeError, ValueError, RuntimeError) as exc:
            return json.dumps({
                "status": "result_unknown",
                "error_code": "E_RESULT_UNKNOWN",
                "message": f"Échec de relecture après création : {exc}",
                "cadwork_ids": [element_id],
                "execution_mode": mode,
            }, ensure_ascii=False)

    if marker_attr is not None and marker_value is not None and _supports_markers(adapter):
        try:
            existing_attr = adapter.get_user_attribute(element_id, marker_attr)
            if existing_attr != "":
                return json.dumps({
                    "status": "result_unknown",
                    "error_code": "E_MARKER_FAILED",
                    "message": (
                        f"L'attribut utilisateur {marker_attr} est déjà occupé ({existing_attr!r}) ; "
                        "aucun écrasement silencieux."
                    ),
                    "cadwork_ids": [element_id],
                    "execution_mode": mode,
                }, ensure_ascii=False)
            adapter.set_user_attribute([element_id], marker_attr, marker_value)
            confirmed_attr = adapter.get_user_attribute(element_id, marker_attr)
            if confirmed_attr != marker_value:
                return json.dumps({
                    "status": "result_unknown",
                    "error_code": "E_MARKER_FAILED",
                    "message": "Le marqueur écrit n'a pas été confirmé à la relecture.",
                    "cadwork_ids": [element_id],
                    "execution_mode": mode,
                }, ensure_ascii=False)
        except (TypeError, ValueError, RuntimeError) as exc:
            return json.dumps({
                "status": "result_unknown",
                "error_code": "E_MARKER_FAILED",
                "message": f"Erreur lors du marquage : {exc}",
                "cadwork_ids": [element_id],
                "execution_mode": mode,
            }, ensure_ascii=False)

    if _supports_readback(adapter):
        try:
            post_snapshot_hash = compute_model_snapshot(adapter)["snapshot_hash"]
        except (TypeError, ValueError, RuntimeError):
            post_snapshot_hash = None

    try:
        guid = adapter.get_element_cadwork_guid(element_id)
    except (TypeError, ValueError) as exc:
        return json.dumps({
            "status": "result_unknown",
            "error_code": "E_RESULT_UNKNOWN",
            "message": f"Élément créé mais lecture du GUID échouée : {exc}",
            "cadwork_ids": [element_id],
            "marker": marker_value,
            "execution_mode": mode,
        }, ensure_ascii=False)

    response: dict[str, Any] = {
        "status": "success",
        "cadwork_ids": [element_id],
        "cadwork_guid": guid,
        "execution_mode": mode,
    }
    if marker_value is not None:
        response["marker"] = marker_value
    if post_snapshot_hash is not None:
        response["post_snapshot_hash"] = post_snapshot_hash
    return json.dumps(response, ensure_ascii=False)


if __name__ == "__main__":
    log_message("Plugin CadIA chargé. Hello:")
    print(
        process_command(
            json.dumps({
                "protocol_version": PROTOCOL_VERSION,
                "action": "hello",
            })
        )
    )
