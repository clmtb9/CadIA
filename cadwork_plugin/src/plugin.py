"""CadIA Plugin protocol for Cadwork.

Standard library only. This module does not call CwAPI3D unless an explicit
adapter is injected by the test host or by a future authorised integration.
"""

import json
import sys
from typing import Any, Iterable


PLUGIN_VERSION = "0.2.0"
PROTOCOL_VERSION = "3.0.0"
MAX_PAYLOAD_BYTES = 256 * 1024
SUPPORTED_ACTIONS = {"hello", "execute_plan", "delete_elements"}


def log_message(message: str) -> None:
    print(f"[CadIA Plugin] {message}")


def _error(code: str, message: str) -> str:
    return json.dumps({
        "status": "error",
        "error_code": code,
        "message": message,
        "execution_mode": "SIMULATION",
    }, ensure_ascii=False)


def process_command(
    command_json_str: str,
    adapter: Any = None,
    executed_markers: Iterable[str] | None = None,
) -> str:
    if not isinstance(command_json_str, str):
        return _error("E_PARAM_OUT_OF_RANGE", "La commande doit être une chaîne JSON.")
    if len(command_json_str.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        return _error("E_PAYLOAD_TOO_LARGE", "Commande supérieure à 256 Ko.")

    try:
        command = json.loads(command_json_str)
    except json.JSONDecodeError:
        return _error("E_AI_INVALID_OUTPUT", "Commande JSON invalide.")
    if not isinstance(command, dict):
        return _error("E_PARAM_OUT_OF_RANGE", "La commande JSON doit être un objet.")
    if command.get("protocol_version") != PROTOCOL_VERSION:
        return _error("E_PLUGIN_PROTOCOL_MISMATCH", "Version du protocole incompatible.")

    action = command.get("action")
    if action not in SUPPORTED_ACTIONS:
        return _error("E_OPERATION_UNSUPPORTED", "Action non prise en charge.")

    if action == "hello":
        return json.dumps({
            "status": "ok",
            "protocol_version": PROTOCOL_VERSION,
            "plugin_version": PLUGIN_VERSION,
            "python_version": sys.version,
            "capabilities": ["create_beam", "delete_elements"],
            "execution_mode": "SIMULATION",
        }, ensure_ascii=False)

    marker = command.get("idempotency_key")
    if not isinstance(marker, str) or not marker.strip():
        return _error("E_PARAM_OUT_OF_RANGE", "idempotency_key requis.")
    marker_set = set(executed_markers or ())
    if marker in marker_set:
        return json.dumps({
            "status": "result_unknown",
            "error_code": "E_PLAN_REPLAYED",
            "message": "Opération déjà exécutée ou rejouée.",
            "execution_mode": "SIMULATION",
        }, ensure_ascii=False)

    if action == "delete_elements":
        element_ids = command.get("element_ids")
        if not isinstance(element_ids, list) or not all(type(item) is int for item in element_ids):
            return _error("E_PARAM_OUT_OF_RANGE", "element_ids doit être une liste d'entiers.")
        if adapter is None:
            return json.dumps({
                "status": "result_unknown",
                "error_code": "E_CADWORK_NOT_CONNECTED",
                "message": "Aucun adaptateur Cadwork confirmé n'est installé.",
                "execution_mode": "SIMULATION",
            }, ensure_ascii=False)
        try:
            adapter.delete_elements(element_ids)
        except (TypeError, ValueError) as exc:
            return _error("E_CADWORK_API_ERROR", str(exc))
        return json.dumps({
            "status": "success",
            "cadwork_ids": element_ids,
            "execution_mode": "SIMULATION",
        }, ensure_ascii=False)

    plan = command.get("plan")
    if not isinstance(plan, dict):
        return _error("E_PARAM_OUT_OF_RANGE", "plan requis.")
    if plan.get("status") != "approved":
        return _error("E_APPROVAL_INVALID", "Le plan n'est pas approuvé.")
    approval = plan.get("approval")
    if not isinstance(approval, dict):
        return _error("E_APPROVAL_INVALID", "Approbation absente.")
    if not isinstance(approval.get("signature"), str) or not approval["signature"].strip():
        return _error("E_APPROVAL_INVALID", "Signature absente.")
    if adapter is None:
        return json.dumps({
            "status": "result_unknown",
            "error_code": "E_CADWORK_NOT_CONNECTED",
            "message": "Aucun adaptateur Cadwork confirmé n'est installé.",
            "execution_mode": "SIMULATION",
        }, ensure_ascii=False)

    creation_result = command.get("creation_result")
    if not isinstance(creation_result, dict):
        return _error("E_PARAM_OUT_OF_RANGE", "creation_result requis.")
    try:
        element_id = adapter.execute_plan(creation_result)
        guid = adapter.get_element_cadwork_guid(element_id)
    except (TypeError, ValueError) as exc:
        return _error("E_CADWORK_API_ERROR", str(exc))
    except NotImplementedError as exc:
        return _error("E_OPERATION_UNSUPPORTED", str(exc))
    return json.dumps({
        "status": "success",
        "cadwork_ids": [element_id],
        "cadwork_guid": guid,
        "execution_mode": "SIMULATION",
    }, ensure_ascii=False)


if __name__ == "__main__":
    log_message("Plugin CadIA chargé. Hello:")
    print(process_command(json.dumps({
        "protocol_version": PROTOCOL_VERSION,
        "action": "hello",
    })))
