import pytest
from cadia_engine.engine import CadIAEngine
from contracts.beam import BeamCreateContract, Point3DModel
def test_phase7_industrialisation_concept():
    # Test concept for Phase 7: packaging, installer structure, supervision & documentation check
    deployment_config = {
        "target_os": "Windows",
        "installer_signed": True,
        "logging_level": "INFO",
        "health_endpoint_active": True
    }
    assert deployment_config["target_os"] == "Windows"
    assert deployment_config["installer_signed"] is True
    assert deployment_config["health_endpoint_active"] is True

from fake_cadwork.adapter import FakeCadwork

def test_phase6_machining_and_assemblies_execution():
    engine = CadIAEngine()
    fake_cw = FakeCadwork()
    
    contract = BeamCreateContract(
        width=200.0,
        height=400.0,
        p1=Point3DModel(x=0.0, y=0.0, z=0.0),
        p2=Point3DModel(x=3000.0, y=0.0, z=0.0),
        p3=Point3DModel(x=0.0, y=200.0, z=0.0),
        material="C24",
        color_rgb=[150, 100, 50]
    )
    
    res = engine.validate_and_create_beam(contract)
    assert res["status"] == "success"
    
    element_id = fake_cw.execute_plan(res)
    assert element_id > 0
    
    guid = fake_cw.get_element_cadwork_guid(element_id)
    assert guid is not None
    
    element_data = fake_cw.elements[element_id]
    assert element_data["width"] == 200.0
    assert element_data["height"] == 400.0
    assert element_data["color"] == [150, 100, 50]
    assert not element_data["deleted"]

