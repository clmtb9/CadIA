import math
from dataclasses import dataclass, field
from itertools import chain
from typing import Any, Dict, List, Tuple

from contracts.beam import BeamCreateContract
from contracts.plan import Plan

Vector = Tuple[float, float, float]
COLLISION_TOLERANCE_MM = 0.5
AABB_GUARD_MM = 0.01


def _dot(a: Vector, b: Vector) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vector, b: Vector) -> Vector:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _subtract(a: Vector, b: Vector) -> Vector:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _normalize(a: Vector) -> Vector:
    length = math.hypot(*a)
    return (a[0] / length, a[1] / length, a[2] / length)


@dataclass(frozen=True)
class OBBBox:
    center: Vector
    axes: Tuple[Vector, Vector, Vector]
    half_lengths: Vector
    aabb_half_lengths: Vector = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        extents = tuple(
            sum(half * abs(axis[i]) for half, axis in zip(self.half_lengths, self.axes))
            for i in range(3)
        )
        object.__setattr__(self, "aabb_half_lengths", extents)

    def aabb_may_overlap(self, other: "OBBBox") -> bool:
        return (
            abs(self.center[0] - other.center[0])
            <= self.aabb_half_lengths[0] + other.aabb_half_lengths[0] + AABB_GUARD_MM
            and abs(self.center[1] - other.center[1])
            <= self.aabb_half_lengths[1] + other.aabb_half_lengths[1] + AABB_GUARD_MM
            and abs(self.center[2] - other.center[2])
            <= self.aabb_half_lengths[2] + other.aabb_half_lengths[2] + AABB_GUARD_MM
        )

    def parallel_separated(self, other: "OBBBox") -> bool:
        if self.axes != other.axes:
            return False
        delta = _subtract(other.center, self.center)
        return any(
            abs(_dot(delta, self.axes[i]))
            > self.half_lengths[i] + other.half_lengths[i] + AABB_GUARD_MM
            for i in (1, 2, 0)
        )

    def coincides(self, other: "OBBBox") -> bool:
        if math.dist(self.center, other.center) > 0.01:
            return False
        unmatched = list(zip(other.axes, other.half_lengths))
        for axis, half_length in zip(self.axes, self.half_lengths):
            for index, (other_axis, other_half_length) in enumerate(unmatched):
                sign = 1 if _dot(axis, other_axis) >= 0 else -1
                endpoint_error = math.hypot(*(
                    half_length * a - sign * other_half_length * b
                    for a, b in zip(axis, other_axis)
                ))
                if endpoint_error <= 0.005:
                    unmatched.pop(index)
                    break
            else:
                return False
        return True

    def intersects(self, other: "OBBBox") -> bool:
        delta = _subtract(other.center, self.center)
        cross_axes = (_cross(a, b) for a in self.axes for b in other.axes)
        axes = chain((self.axes[1], self.axes[2], self.axes[0]), other.axes, cross_axes)
        for axis in axes:
            axis_length = math.hypot(*axis)
            if axis_length < 1e-12:
                continue
            radius_a = (self.half_lengths[0] * abs(_dot(axis, self.axes[0]))
                        + self.half_lengths[1] * abs(_dot(axis, self.axes[1]))
                        + self.half_lengths[2] * abs(_dot(axis, self.axes[2])))
            radius_b = (other.half_lengths[0] * abs(_dot(axis, other.axes[0]))
                        + other.half_lengths[1] * abs(_dot(axis, other.axes[1]))
                        + other.half_lengths[2] * abs(_dot(axis, other.axes[2])))
            if radius_a + radius_b - abs(_dot(axis, delta)) <= COLLISION_TOLERANCE_MM * axis_length:
                return False
        return True


class CadIAEngine:
    """Validate simulated beams without changing the remembered state."""

    def __init__(self) -> None:
        self.existing_boxes: List[OBBBox] = []

    def compute_beam_box(self, contract: BeamCreateContract) -> OBBBox:
        p1 = (contract.p1.x, contract.p1.y, contract.p1.z)
        p2 = (contract.p2.x, contract.p2.y, contract.p2.z)
        p3 = (contract.p3.x, contract.p3.y, contract.p3.z)
        axis = _subtract(p2, p1)
        direction = _subtract(p3, p1)
        longitudinal = _normalize(axis)
        width_axis = _normalize(_cross(_normalize(direction), longitudinal))
        height_axis = _cross(longitudinal, width_axis)
        center = (p1[0] + axis[0] / 2, p1[1] + axis[1] / 2, p1[2] + axis[2] / 2)
        return OBBBox(center, (longitudinal, width_axis, height_axis),
                      (math.hypot(*axis) / 2, contract.width / 2, contract.height / 2))

    def check_collision(self, new_box: OBBBox) -> bool:
        return any(
            box.coincides(new_box)
            or (box.aabb_may_overlap(new_box) and not box.parallel_separated(new_box)
                and box.intersects(new_box))
            for box in self.existing_boxes
        )

    def validate_beam(self, contract: BeamCreateContract) -> Dict[str, Any]:
        contract = BeamCreateContract.model_validate(contract.model_dump())
        box = self.compute_beam_box(contract)
        if self.check_collision(box):
            return {
                "status": "error",
                "error_code": "E_VALIDATION_FAILED",
                "message": "Collision détectée avec une poutre existante.",
            }
        warnings = []
        if max(contract.width, contract.height) > 2 * box.half_lengths[0]:
            warnings.append({
                "code": "W_SECTION_EXCEEDS_LENGTH",
                "severity": "warning",
                "message": "La largeur ou la hauteur dépasse la longueur de la poutre.",
            })
        return {
            "status": "success",
            "action": "create_rectangular_beam_points",
            "parameters": contract.model_dump(exclude={"schema_version"}),
            "warnings": warnings,
        }

    def validate_plan(self, plan: Plan) -> Dict[str, Any]:
        plan = Plan.model_validate(plan.model_dump())
        if plan.status != "draft" or plan.operations[0].execution_status != "proposed":
            return {"status": "error", "error_code": "E_VALIDATION_FAILED",
                    "message": "Le plan doit être un brouillon non exécuté."}
        result = self.validate_beam(plan.operations[0].parameters)
        if result["status"] == "success":
            result["plan_id"] = plan.plan_id
            result["operation_id"] = plan.operations[0].operation_id
        return result

    def record_executed_beam(self, contract: BeamCreateContract) -> None:
        self.existing_boxes.append(self.compute_beam_box(contract))
