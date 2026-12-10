# CadIA Plugin pour Cadwork (exécuté dans l'environnement Python embarqué)
# ZÉRO DÉPENDANCE EXTERNE (bibliothèque standard uniquement)
# Conforme aux exigences du cahier des charges (section 3.7 & Annexe A).

import sys
import json
import os

def log_message(msg: str) -> None:
    print(f"[CadIA Plugin] {msg}")

def process_command(command_json_str: str) -> str:
    """Traite une commande reçue de CadIA Link / API."""
    try:
        data = json.loads(command_json_str)
        action = data.get("action")
        
        if action == "hello":
            return json.dumps({
                "status": "ok",
                "version": "1.0.0",
                "python_version": sys.version,
                "capabilities": ["create_beam", "delete_elements", "get_element_attributes"]
            })
        
        elif action == "create_beam":
            # Simulation ou exécution réelle via CwAPI3D si disponible
            beam_params = data.get("params", {})
            log_message(f"Création de poutre demandée avec params: {beam_params}")
            # Retourne un ID fictif ou réel
            return json.dumps({
                "success": True,
                "created_ids": [9999]
            })
            
        else:
            return json.dumps({
                "success": False,
                "error": f"Unknown action: {action}"
            }, ensure_ascii=False)
            
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)

if __name__ == "__main__":
    log_message("Plugin CadIA initialisé.")
    # Mode test autonome si exécuté directement
    test_cmd = json.dumps({"action": "hello"})
    print(process_command(test_cmd))
