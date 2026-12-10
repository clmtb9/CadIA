from contracts.beam import BeamCreateContract, Point3DModel
from cadia_engine.engine import CadIAEngine


def test_engine_create_and_collision():
    engine = CadIAEngine()
    
    contract1 = BeamCreateContract(
        width=200.0,
        height=400.0,
        p1=Point3DModel(x=0, y=0, z=0),
        p2=Point3DModel(x=8000, y=0, z=0),
        p3=Point3DModel(x=0, y=200, z=0)
    )
    
    res1 = engine.validate_beam(contract1)
    assert res1["status"] == "success"
    assert res1["action"] == "create_rectangular_beam_points"
    assert engine.existing_boxes == []

    res1_again = engine.validate_beam(contract1)
    assert res1_again["status"] == "success"
    assert engine.existing_boxes == []

    engine.record_executed_beam(contract1)
    
    # Try creating overlapping beam (collision)
    contract2 = BeamCreateContract(
        width=200.0,
        height=400.0,
        p1=Point3DModel(x=1000, y=0, z=0),
        p2=Point3DModel(x=5000, y=0, z=0),
        p3=Point3DModel(x=0, y=200, z=0)
    )
    
    res2 = engine.validate_beam(contract2)
    assert res2["status"] == "error"
    assert "Collision" in res2["message"]
