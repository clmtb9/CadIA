# Module CadIA Link (Agent local Windows)
# Responsable de la liaison sécurisée entre l'API locale et CadIA Plugin dans Cadwork.

import json
import os
import requests
from typing import Dict, Any, List, Optional

class CadIALink:
    """Agent local pour communiquer avec l'API CadIA et piloter Cadwork."""
    
    def __init__(self, api_base_url: str = "http://localhost:8000"):
        self.api_base_url = api_base_url
        self.paired = False

    def check_health(self) -> Dict[str, Any]:
        """Vérifie l'état de l'API locale."""
        try:
            res = requests.get(f"{self.api_base_url}/health", timeout=5)
            if res.status_code == 200:
                return res.json()
            return {"status": "error", "code": res.status_code}
        except Exception as e:
            return {"status": "offline", "error": str(e)}

    def execute_plan(self, plan_data: Dict[str, Any]) -> Dict[str, Any]:
        """Transmet un plan approuvé à l'API pour exécution réelle."""
        try:
            res = requests.post(f"{self.api_base_url}/api/execute", json=plan_data, timeout=10)
            if res.status_code == 200:
                return res.json()
            return {"success": False, "error": f"HTTP error {res.status_code}", "details": res.text}
        except Exception as e:
            return {"success": False, "error": str(e)}
