import math
import uuid
from types import SimpleNamespace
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

    def __init__(self, document_name: str = "TestPython.3d") -> None:
        self.elements: Dict[int, Dict[str, Any]] = {}
        self._next_id: int = 1
        self.selected_ids: List[int] = []
        self.document_name: str = document_name
        self.document_path: str = f"D:\\CadIA\\SIMULATION\\{document_name}"
        self.execution_log: List[Dict[str, Any]] = []

    def get_3d_file_name(self) -> str:
        return self.document_name

    def get_3d_file_path(self) -> str:
        return self.document_path

    def _active_element(self, element_id: int) -> Dict[str, Any]:
        if type(element_id) is not int or element_id <= 0:
            raise TypeError(f"SIMULATION : identifiant d'élément invalide : {element_id!r}")
        element = self.elements.get(element_id)
        if element is None or element["deleted"]:
            raise ValueError(f"Élément introuvable ou supprimé : {element_id}")
        return element

    def create_rectangular_beam_points(
        self,
        width: float,
        height: float,
        p1: Dict[str, float],
        p2: Dict[str, float],
        p3: Dict[str, float],
        material: Optional[str] = "C24",
    ) -> int:
        beam = BeamCreateContract.model_validate({
            "width": width,
            "height": height,
            "p1": p1,
            "p2": p2,
            "p3": p3,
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
            "user_attributes": {},
            "deleted": False,
        }

        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "create_rectangular_beam_points",
            "element_id": element_id,
            "guid": guid,
            "warnings": validation["warnings"],
            "args": {
                "width": width,
                "height": height,
                "p1": p1,
                "p2": p2,
                "p3": p3,
                "material": beam.material,
            },
        })
        return element_id

    def get_all_identifiable_element_ids(self) -> List[int]:
        return [
            eid
            for eid, element in sorted(self.elements.items())
            if not element["deleted"]
        ]

    def get_active_identifiable_element_ids(self) -> List[int]:
        identifiable = set(self.get_all_identifiable_element_ids())
        return [eid for eid in self.selected_ids if eid in identifiable]

    def get_user_attribute(self, element_id: int, number: int) -> str:
        if type(number) is not int or number <= 0:
            raise ValueError("SIMULATION : le numéro d'attribut utilisateur doit être > 0.")
        element = self._active_element(element_id)
        attrs: Dict[int, str] = element.setdefault("user_attributes", {})
        return str(attrs.get(number, ""))

    def set_user_attribute(
        self,
        element_ids: List[int],
        number: int,
        user_attribute: str,
    ) -> None:
        if type(number) is not int or number <= 0:
            raise ValueError("SIMULATION : le numéro d'attribut utilisateur doit être > 0.")
        if not isinstance(user_attribute, str):
            raise TypeError("SIMULATION : la valeur d'attribut utilisateur doit être une chaîne.")
        missing = [
            eid
            for eid in element_ids
            if eid not in self.elements or self.elements[eid]["deleted"]
        ]
        if missing:
            raise ValueError(f"Éléments introuvables ou supprimés : {missing}")
        for eid in element_ids:
            attrs: Dict[int, str] = self.elements[eid].setdefault("user_attributes", {})
            attrs[number] = user_attribute
        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "set_user_attribute",
            "element_ids": list(element_ids),
            "number": number,
            "user_attribute": user_attribute,
        })

    def get_width(self, element_id: int) -> float:
        element = self._active_element(element_id)
        return float(element["width"])

    def get_height(self, element_id: int) -> float:
        element = self._active_element(element_id)
        return float(element["height"])

    def get_length(self, element_id: int) -> float:
        element = self._active_element(element_id)
        p1 = element["p1"]
        p2 = element["p2"]
        return float(
            math.hypot(
                float(p2["x"]) - float(p1["x"]),
                float(p2["y"]) - float(p1["y"]),
                float(p2["z"]) - float(p1["z"]),
            )
        )

    def get_p1(self, element_id: int) -> Any:
        element = self._active_element(element_id)
        p1 = element["p1"]
        return SimpleNamespace(x=float(p1["x"]), y=float(p1["y"]), z=float(p1["z"]))

    def _beam_axes(self, element_id: int) -> Any:
        element = self._active_element(element_id)
        beam = BeamCreateContract.model_validate({
            key: element[key] for key in ("width", "height", "p1", "p2", "p3")
        })
        return CadIAEngine().compute_beam_box(beam).axes

    def get_xl(self, element_id: int) -> Any:
        xl = self._beam_axes(element_id)[0]
        return SimpleNamespace(x=float(xl[0]), y=float(xl[1]), z=float(xl[2]))

    def get_yl(self, element_id: int) -> Any:
        yl = self._beam_axes(element_id)[1]
        return SimpleNamespace(x=float(yl[0]), y=float(yl[1]), z=float(yl[2]))

    def get_zl(self, element_id: int) -> Any:
        zl = self._beam_axes(element_id)[2]
        return SimpleNamespace(x=float(zl[0]), y=float(zl[1]), z=float(zl[2]))

    def refresh(self) -> None:
        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "refresh",
        })

    def set_color(self, element_ids: List[int], color_id: int) -> None:
        if type(color_id) is not int:
            raise TypeError("L'identifiant de couleur doit être un entier")
        missing = [
            eid
            for eid in element_ids
            if eid not in self.elements or self.elements[eid]["deleted"]
        ]
        if missing:
            raise ValueError(f"Éléments introuvables ou supprimés : {missing}")
        for eid in element_ids:
            self.elements[eid]["color_id"] = color_id
        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "set_color",
            "element_ids": element_ids,
            "color_id": color_id,
        })

    def get_element_cadwork_guid(self, element_id: int) -> str:
        if element_id in self.elements and not self.elements[element_id]["deleted"]:
            return str(self.elements[element_id]["guid"])
        raise ValueError(f"Élément introuvable ou supprimé : {element_id}")

    def delete_elements(self, element_ids: List[int]) -> None:
        missing = [
            eid
            for eid in element_ids
            if eid not in self.elements or self.elements[eid]["deleted"]
        ]
        if missing:
            raise ValueError(f"Éléments introuvables ou supprimés : {missing}")
        for eid in element_ids:
            self.elements[eid]["deleted"] = True
        self.execution_log.append({
            "mode": self.execution_mode,
            "function": "delete_elements",
            "element_ids": element_ids,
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
        raise NotImplementedError(f"Action non supportée : {action}")
