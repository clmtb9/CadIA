# Adaptateur réel CwAPI3D (exécuté dans le Python embarqué de Cadwork 2025).
# N'utilise que les fonctions listées comme "Vérifié" dans docs/CADWORK_API.md.
from typing import Any, Dict, List
from importlib import import_module


class RealCadwork:
    """Même interface que FakeCadwork, branchée sur CwAPI3D."""

    def __init__(self, cadwork_module=None, element_controller=None, visualization_controller=None):
        if cadwork_module is None:
            cadwork_module = import_module("cadwork")
        if element_controller is None:
            element_controller = import_module("element_controller")
        if visualization_controller is None:
            visualization_controller = import_module("visualization_controller")
        self._cw = cadwork_module
        self._ec = element_controller
        self._vc = visualization_controller

    def _point(self, p: Dict[str, float]):
        return self._cw.point_3d(float(p["x"]), float(p["y"]), float(p["z"]))

    def create_rectangular_beam_points(self, width: float, height: float, p1, p2, p3) -> int:
        result = self._ec.create_rectangular_beam_points(
            float(width), float(height), self._point(p1), self._point(p2), self._point(p3)
        )
        return result[0] if isinstance(result, (list, tuple)) else result

    def set_color(self, element_ids: List[int], color_id: int) -> None:
        # CwAPI3D attend un identifiant de couleur Cadwork (int), pas un RGB.
        self._vc.set_color(list(element_ids), int(color_id))

    def get_element_cadwork_guid(self, element_id: int) -> str:
        return self._ec.get_element_cadwork_guid(element_id)

    def delete_elements(self, element_ids: List[int]) -> None:
        self._ec.delete_elements(list(element_ids))

    def execute_plan(self, creation_result: Dict[str, Any]) -> int:
        if creation_result["status"] != "success":
            raise ValueError("Impossible d'exécuter un plan en erreur.")
        action = creation_result["action"]
        params = creation_result["parameters"]
        if action != "create_rectangular_beam_points":
            raise NotImplementedError(f"Action non supportée : {action}")
        eid = self.create_rectangular_beam_points(
            params["width"], params["height"], params["p1"], params["p2"], params["p3"]
        )
        if "color_id" in params:
            self.set_color([eid], params["color_id"])
        return eid
