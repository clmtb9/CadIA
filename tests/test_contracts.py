import pytest
from contracts.beam import BeamCreateContract, Point3DModel


def test_beam_contract_valid():
    contract = BeamCreateContract(
        width=200.0,
        height=400.0,
        p1=Point3DModel(x=0, y=0, z=0),
        p2=Point3DModel(x=8000, y=0, z=0),
        p3=Point3DModel(x=0, y=200, z=0),
        material="C24",
        color_rgb=[120, 100, 80]
    )
    assert contract.width == 200.0
    assert contract.height == 400.0
    assert contract.schema_version == "1.0.0"
    assert contract.color_rgb == [120, 100, 80]


def test_beam_contract_invalid_dimensions():
    with pytest.raises(Exception):
        BeamCreateContract(
            width=-100.0,
            height=400.0,
            p1=Point3DModel(),
            p2=Point3DModel(x=1000),
            p3=Point3DModel(y=100)
        )


def test_beam_contract_invalid_color():
    with pytest.raises(Exception):
        BeamCreateContract(
            width=200.0,
            height=400.0,
            p1=Point3DModel(),
            p2=Point3DModel(x=1000),
            p3=Point3DModel(y=100),
            color_rgb=[300, 100, -10]
        )
