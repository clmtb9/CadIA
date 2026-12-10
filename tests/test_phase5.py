import pytest
from cadia_engine.engine import CadIAEngine
from contracts.beam import BeamCreateContract, Point3DModel

def test_phase5_advanced_generator_concept():
    engine = CadIAEngine()
    
    # Test parametric generation logic for multiple joists / posts (Phase 5 concept)
    # E.g., generating a grid or parallel joists
    bay_length = 4000.0
    joist_count = 5
    spacing = bay_length / (joist_count - 1)
    
    joists = []
    for i in range(joist_count):
        y_pos = i * spacing
        contract = BeamCreateContract(
            width=100.0,
            height=200.0,
            p1=Point3DModel(x=0.0, y=y_pos, z=0.0),
            p2=Point3DModel(x=5000.0, y=y_pos, z=0.0),
            p3=Point3DModel(x=0.0, y=y_pos, z=100.0),
            material="C24"
        )
        res = engine.validate_and_create_beam(contract)
        assert res["status"] == "success"
        joists.append(res)
    
    assert len(joists) == joist_count
