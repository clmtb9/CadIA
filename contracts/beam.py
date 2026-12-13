import math
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Point3DModel(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    x: float = Field(default=0.0, ge=-1e9, le=1e9)
    y: float = Field(default=0.0, ge=-1e9, le=1e9)
    z: float = Field(default=0.0, ge=-1e9, le=1e9)


class BeamCreateContract(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    schema_version: Literal["1.0.0"] = Field(default="1.0.0", description="Version du contrat")
    width: float = Field(..., gt=0.0, le=1e9, description="Largeur de la poutre en mm")
    height: float = Field(..., gt=0.0, le=1e9, description="Hauteur de la poutre en mm")
    p1: Point3DModel = Field(..., description="Premier point (origine)")
    p2: Point3DModel = Field(..., description="Deuxième point (direction/longueur)")
    p3: Point3DModel = Field(..., description="Troisième point (orientation/plan)")
    material: Optional[str] = Field(default="C24", description="Matériau de la poutre")
    color_rgb: List[int] = Field(default_factory=lambda: [200, 150, 100], description="Couleur RGB [R, G, B]")

    @field_validator("color_rgb")
    @classmethod
    def validate_color(cls, v: List[int]) -> List[int]:
        if len(v) != 3 or not all(type(c) is int and 0 <= c <= 255 for c in v):
            raise ValueError("color_rgb doit contenir exactement 3 entiers entre 0 et 255")
        return v

    @model_validator(mode="after")
    def validate_geometry(self) -> "BeamCreateContract":
        axis = (self.p2.x - self.p1.x, self.p2.y - self.p1.y, self.p2.z - self.p1.z)
        direction = (self.p3.x - self.p1.x, self.p3.y - self.p1.y, self.p3.z - self.p1.z)
        length = math.hypot(*axis)
        orientation_length = math.hypot(*direction)
        if not math.isfinite(length) or length <= 0.01:
            raise ValueError("La longueur doit être finie et supérieure à 0,01 mm")
        if not math.isfinite(orientation_length) or orientation_length <= 0.01:
            raise ValueError("Le point d'orientation doit être distinct du départ")
        unit_axis = tuple(value / length for value in axis)
        unit_direction = tuple(value / orientation_length for value in direction)
        cross = (
            unit_axis[1] * unit_direction[2] - unit_axis[2] * unit_direction[1],
            unit_axis[2] * unit_direction[0] - unit_axis[0] * unit_direction[2],
            unit_axis[0] * unit_direction[1] - unit_axis[1] * unit_direction[0],
        )
        if math.hypot(*cross) * orientation_length <= 0.01:
            raise ValueError("L'orientation ne doit pas être colinéaire à l'axe")
        if not all(math.isfinite(value) for value in (
            self.p1.x + axis[0] / 2, self.p1.y + axis[1] / 2, self.p1.z + axis[2] / 2,
            length + self.width + self.height,
        )):
            raise ValueError("Les dimensions ou coordonnées sont trop grandes")
        return self
