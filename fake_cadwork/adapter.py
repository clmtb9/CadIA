import uuid
from typing import Any, Dict, List, Optional

from cadia_engine.engine import CadIAEngine
from contracts.beam import BeamCreateContract


class PartialSimulationError(RuntimeError):
    def __init__(self, element_id: int, step: str) -> None:
        self.element_id = element_id
        self.step = step
        super().__init__(f"SIMULATION : échec après création de l'élément {element_id} ({step})")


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
        p3: Dict[str, float],
        material: Optional[str] = "C24"
    ) -> int:
        beam = BeamCreateContract.model_validate({
            "width": width, "height": height, "p1": p1, "p2": p2, "p3": p3,
            "material": material,
        })
        engine = CadIAEngine()
        for element in self.elements.values():
            if not element["deleted"]:
                engine.record_executed_beam(BeamCreateContract.model_validate({
                    key: element[key] for key in ("width", "height", "p1", "p2", "p3")
                }))
        validation = engine.validate_beam(beam)
        if validation["status"] != "success":
            raise ValueError(validation["message"])
        width, height = beam.width, beam.height
        p1, p2, p3 = (point.model_dump() for point in (beam.p1, beam.p2, beam.p3))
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
            "material": beam.material,
            "color_id": None,
            "deleted": False
        }
        
        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "create_rectangular_beam_points",
            "element_id": element_id,
            "guid": guid,
            "warnings": validation["warnings"],
            "args": {"width": width, "height": height, "p1": p1, "p2": p2, "p3": p3,
                     "material": beam.material}
        })
        return element_id

    def set_color(self, element_ids: List[int], color_id: int) -> None:
        if type(color_id) is not int:
            raise TypeError("L'identifiant de couleur doit être un entier")
        missing = [eid for eid in element_ids if eid not in self.elements or self.elements[eid]["deleted"]]
        if missing:
            raise ValueError(f"Éléments introuvables ou supprimés : {missing}")
        for eid in element_ids:
            self.elements[eid]["color_id"] = color_id
        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "set_color",
            "element_ids": element_ids,
            "color_id": color_id
        })

    def get_element_cadwork_guid(self, element_id: int) -> str:
        if element_id in self.elements and not self.elements[element_id]["deleted"]:
            return self.elements[element_id]["guid"]
        raise ValueError(f"Élément introuvable ou supprimé : {element_id}")

    def delete_elements(self, element_ids: List[int]) -> None:
        missing = [eid for eid in element_ids if eid not in self.elements or self.elements[eid]["deleted"]]
        if missing:
            raise ValueError(f"Éléments introuvables ou supprimés : {missing}")
        for eid in element_ids:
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
            beam = BeamCreateContract.model_validate(params)
            eid = self.create_rectangular_beam_points(
                width=beam.width,
                height=beam.height,
                p1=beam.p1.model_dump(),
                p2=beam.p2.model_dump(),
                p3=beam.p3.model_dump(),
                material=beam.material,
            )
            if beam.color_id is not None:
                try:
                    self.set_color([eid], beam.color_id)
                except (TypeError, ValueError) as exc:
                    raise PartialSimulationError(eid, "application de la couleur") from exc
            return eid
        else:
            raise NotImplementedError(f"Action non supportée : {action}")
