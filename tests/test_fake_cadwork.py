import pytest
from contracts.beam import BeamCreateContract, Point3DModel
from cadia_engine.engine import CadIAEngine
from fake_cadwork.adapter import FakeCadwork


def test_fake_cadwork_lifecycle_execution():
    engine = CadIAEngine()
    fake_cw = FakeCadwork()
    
    contract = BeamCreateContract(
        width=200.0,
        height=400.0,
        p1=Point3DModel(x=0, y=0, z=0),
        p2=Point3DModel(x=8000, y=0, z=0),
        p3=Point3DModel(x=0, y=200, z=0),
        color_rgb=[100, 150, 200]
    )
    
    # 1. Engine validation & command generation
    result = engine.validate_beam(contract)
    assert result["status"] == "success"
    
    # 2. Execution on FakeCadwork
    element_id = fake_cw.execute_plan(result)
    assert element_id == 1
    assert fake_cw.execution_mode == "SIMULATION"
    
    # 3. Read back GUID & properties
    guid = fake_cw.get_element_cadwork_guid(element_id)
    assert isinstance(guid, str)
    assert len(guid) > 0
    assert fake_cw.elements[element_id]["color"] == [100, 150, 200]
    assert all(entry["mode"] == "SIMULATION" for entry in fake_cw.execution_log)
    
    # 4. Delete elements
    fake_cw.delete_elements([element_id])
    assert fake_cw.elements[element_id]["deleted"] is True
    
    with pytest.raises(ValueError):
        fake_cw.get_element_cadwork_guid(element_id)
