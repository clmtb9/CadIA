from typing import Any, Dict, List
from contracts.beam import BeamCreateContract


class OBBBox:
    """Oriented Bounding Box representation for minimal collision detection."""
    def __init__(self, min_x: float, max_x: float, min_y: float, max_y: float, min_z: float, max_z: float):
        self.min_x = min_x
        self.max_x = max_x
        self.min_y = min_y
        self.max_y = max_y
        self.min_z = min_z
        self.max_z = max_z

    def intersects(self, other: 'OBBBox') -> bool:
        return (
            self.min_x <= other.max_x and self.max_x >= other.min_x and
            self.min_y <= other.max_y and self.max_y >= other.min_y and
            self.min_z <= other.max_z and self.max_z >= other.min_z
        )


class CadIAEngine:
    """Minimal CadIA Engine for validating plans, checking collisions, and generating beam commands."""
    
    def __init__(self):
        self.existing_boxes: List[OBBBox] = []

    def compute_beam_box(self, contract: BeamCreateContract) -> OBBBox:
        # Compute bounding box from p1 and p2 plus width/height margins
        xs = [contract.p1.x, contract.p2.x]
        ys = [contract.p1.y, contract.p2.y]
        zs = [contract.p1.z, contract.p2.z]
        
        margin = max(contract.width, contract.height) / 2.0
        return OBBBox(
            min_x=min(xs) - margin,
            max_x=max(xs) + margin,
            min_y=min(ys) - margin,
            max_y=max(ys) + margin,
            min_z=min(zs) - margin,
            max_z=max(zs) + margin
        )

    def check_collision(self, new_box: OBBBox) -> bool:
        for box in self.existing_boxes:
            if box.intersects(new_box):
                return True
        return False

    def validate_beam(self, contract: BeamCreateContract) -> Dict[str, Any]:
        """Validate a beam and prepare its command without changing engine state."""
        box = self.compute_beam_box(contract)

        if self.check_collision(box):
            return {
                "status": "error",
                "message": "Collision détectée avec une poutre existante (OBB intersection)."
            }

        return {
            "status": "success",
            "action": "create_rectangular_beam_points",
            "parameters": {
                "width": contract.width,
                "height": contract.height,
                "p1": {"x": contract.p1.x, "y": contract.p1.y, "z": contract.p1.z},
                "p2": {"x": contract.p2.x, "y": contract.p2.y, "z": contract.p2.z},
                "p3": {"x": contract.p3.x, "y": contract.p3.y, "z": contract.p3.z},
                "color_rgb": contract.color_rgb,
                "material": contract.material
            }
        }

    def record_executed_beam(self, contract: BeamCreateContract) -> None:
        """Record geometry only after the adapter confirms that execution succeeded."""
        self.existing_boxes.append(self.compute_beam_box(contract))
