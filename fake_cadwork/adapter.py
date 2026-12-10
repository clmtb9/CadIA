import uuid
from typing import Any, Dict, List


class FakeCadwork:
    """SIMULATION only: this adapter does not create or inspect real Cadwork elements."""

    execution_mode = "SIMULATION"
    
    def __init__(self):
        self.elements: Dict[int, Dict[str, Any]] = {}
        self._next_id: int = 1
        self.execution_log: List[Dict[str, Any]] = []

    def create_rectangular_beam_points(
        self,
        width: float,
        height: float,
        p1: Dict[str, float],
        p2: Dict[str, float],
        p3: Dict[str, float]
    ) -> int:
        element_id = self._next_id
        self._next_id += 1
        
        guid = str(uuid.uuid4())
        self.elements[element_id] = {
            "id": element_id,
            "guid": guid,
            "width": width,
            "height": height,
            "p1": p1,
            "p2": p2,
            "p3": p3,
            "color": [200, 150, 100],
            "deleted": False
        }
        
        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "create_rectangular_beam_points",
            "element_id": element_id,
            "guid": guid,
            "args": {"width": width, "height": height, "p1": p1, "p2": p2, "p3": p3}
        })
        return element_id

    def set_color(self, element_ids: List[int], color_rgb: List[int]) -> None:
        for eid in element_ids:
            if eid in self.elements and not self.elements[eid]["deleted"]:
                self.elements[eid]["color"] = color_rgb
        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "set_color",
            "element_ids": element_ids,
            "color_rgb": color_rgb
        })

    def get_element_cadwork_guid(self, element_id: int) -> str:
        if element_id in self.elements and not self.elements[element_id]["deleted"]:
            return self.elements[element_id]["guid"]
        raise ValueError(f"Élément introuvable ou supprimé : {element_id}")

    def delete_elements(self, element_ids: List[int]) -> None:
        for eid in element_ids:
            if eid in self.elements:
                self.elements[eid]["deleted"] = True
        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "delete_elements",
            "element_ids": element_ids
        })

    def execute_plan(self, creation_result: Dict[str, Any]) -> int:
        """Executes a validated plan result from CadIAEngine on FakeCadwork."""
        if creation_result["status"] != "success":
            raise ValueError("Impossible d'exécuter un plan en erreur.")
            
        params = creation_result["parameters"]
        action = creation_result["action"]
        
        if action == "create_rectangular_beam_points":
            eid = self.create_rectangular_beam_points(
                width=params["width"],
                height=params["height"],
                p1=params["p1"],
                p2=params["p2"],
                p3=params["p3"]
            )
            if "color_rgb" in params:
                self.set_color([eid], params["color_rgb"])
            return eid
        else:
            raise NotImplementedError(f"Action non supportée : {action}")
