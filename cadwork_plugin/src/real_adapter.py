"""Adaptateur réel CwAPI3D (exécuté dans le Python embarqué de Cadwork 2025).

N'utilise strictement que les fonctions inventoriées et vérifiées en Cadwork 2025
build 533 dans ``docs/CADWORK_API.md``. Bibliothèque standard uniquement.
"""

from importlib import import_module
from typing import Any, Dict, List


class RealCadwork:
    """Même interface que FakeCadwork, branchée sur CwAPI3D."""

    execution_mode = "CADWORK"

    def __init__(
        self,
        cadwork_module: Any = None,
        element_controller: Any = None,
        visualization_controller: Any = None,
        attribute_controller: Any = None,
        geometry_controller: Any = None,
        utility_controller: Any = None,
    ) -> None:
        if cadwork_module is None:
            cadwork_module = import_module("cadwork")
        if element_controller is None:
            element_controller = import_module("element_controller")
        if visualization_controller is None:
            visualization_controller = import_module("visualization_controller")
        self._cw = cadwork_module
        self._ec = element_controller
        self._vc = visualization_controller
        self._ac = attribute_controller
        self._gc = geometry_controller
        self._uc = utility_controller

    def _utility_ctrl(self) -> Any:
        if self._uc is None:
            self._uc = import_module("utility_controller")
        return self._uc

    def get_3d_file_name(self) -> str:
        return str(self._utility_ctrl().get_3d_file_name())

    def get_3d_file_path(self) -> str:
        return str(self._utility_ctrl().get_3d_file_path())

    def check_autostart(self, api_name: str) -> int:
        uc = self._utility_ctrl()
        check_fn = getattr(uc, "check_autostart", None)
        if callable(check_fn):
            return int(check_fn(str(api_name)))
        try:
            return int(uc.api_autostart(str(api_name), -1))
        except TypeError:
            # Cadwork 2025 build 533 C++ binding uses unsigned int (rejects -1)
            return -1

    def _attribute_ctrl(self) -> Any:
        if self._ac is None:
            self._ac = import_module("attribute_controller")
        return self._ac

    def _geometry_ctrl(self) -> Any:
        if self._gc is None:
            self._gc = import_module("geometry_controller")
        return self._gc

    def _point(self, p: Dict[str, float]) -> Any:
        return self._cw.point_3d(float(p["x"]), float(p["y"]), float(p["z"]))

    def create_rectangular_beam_points(
        self,
        width: float,
        height: float,
        p1: Dict[str, float],
        p2: Dict[str, float],
        p3: Dict[str, float],
    ) -> int:
        result = self._ec.create_rectangular_beam_points(
            float(width),
            float(height),
            self._point(p1),
            self._point(p2),
            self._point(p3),
        )
        return int(result[0] if isinstance(result, (list, tuple)) else result)

    def get_all_identifiable_element_ids(self) -> List[int]:
        return [int(eid) for eid in self._ec.get_all_identifiable_element_ids()]

    def get_active_identifiable_element_ids(self) -> List[int]:
        return [int(eid) for eid in self._ec.get_active_identifiable_element_ids()]

    def get_user_attribute(self, element_id: int, number: int) -> str:
        return str(self._attribute_ctrl().get_user_attribute(int(element_id), int(number)))

    def set_user_attribute(
        self,
        element_ids: List[int],
        number: int,
        user_attribute: str,
    ) -> None:
        self._attribute_ctrl().set_user_attribute(
            [int(eid) for eid in element_ids],
            int(number),
            str(user_attribute),
        )

    def get_width(self, element_id: int) -> float:
        return float(self._geometry_ctrl().get_width(int(element_id)))

    def get_height(self, element_id: int) -> float:
        return float(self._geometry_ctrl().get_height(int(element_id)))

    def get_length(self, element_id: int) -> float:
        return float(self._geometry_ctrl().get_length(int(element_id)))

    def get_p1(self, element_id: int) -> Any:
        return self._geometry_ctrl().get_p1(int(element_id))

    def get_xl(self, element_id: int) -> Any:
        return self._geometry_ctrl().get_xl(int(element_id))

    def get_yl(self, element_id: int) -> Any:
        return self._geometry_ctrl().get_yl(int(element_id))

    def get_zl(self, element_id: int) -> Any:
        return self._geometry_ctrl().get_zl(int(element_id))

    def refresh(self) -> None:
        refresh_fn = getattr(self._vc, "refresh", None)
        if callable(refresh_fn):
            refresh_fn()

    def set_color(self, element_ids: List[int], color_id: int) -> None:
        # CwAPI3D attend un identifiant de couleur Cadwork (int), pas un RGB.
        self._vc.set_color([int(eid) for eid in element_ids], int(color_id))

    def get_element_cadwork_guid(self, element_id: int) -> str:
        return str(self._ec.get_element_cadwork_guid(int(element_id)))

    def delete_elements(self, element_ids: List[int]) -> None:
        self._ec.delete_elements([int(eid) for eid in element_ids])

    def execute_plan(self, creation_result: Dict[str, Any]) -> int:
        if creation_result["status"] != "success":
            raise ValueError("Impossible d'exécuter un plan en erreur.")
        action = creation_result["action"]
        params = creation_result["parameters"]
        if action != "create_rectangular_beam_points":
            raise NotImplementedError(f"Action non supportée : {action}")
        eid = self.create_rectangular_beam_points(
            params["width"],
            params["height"],
            params["p1"],
            params["p2"],
            params["p3"],
        )
        if params.get("color_id") is not None:
            self.set_color([eid], params["color_id"])
        return eid
