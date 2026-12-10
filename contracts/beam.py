from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class Point3DModel(BaseModel):
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0


class BeamCreateContract(BaseModel):
    schema_version: str = Field(default="1.0.0", description="Version du contrat")
    width: float = Field(..., gt=0.0, description="Largeur de la poutre en mm")
    height: float = Field(..., gt=0.0, description="Hauteur de la poutre en mm")
    p1: Point3DModel = Field(..., description="Premier point (origine)")
    p2: Point3DModel = Field(..., description="Deuxième point (direction/longueur)")
    p3: Point3DModel = Field(..., description="Troisième point (orientation/plan)")
    material: Optional[str] = Field(default="C24", description="Matériau de la poutre")
    color_rgb: List[int] = Field(default=[200, 150, 100], description="Couleur RGB [R, G, B]")

    @field_validator("color_rgb")
    @classmethod
    def validate_color(cls, v: List[int]) -> List[int]:
        if len(v) != 3 or not all(0 <= c <= 255 for c in v):
            raise ValueError("color_rgb doit contenir exactement 3 entiers entre 0 et 255")
        return v
