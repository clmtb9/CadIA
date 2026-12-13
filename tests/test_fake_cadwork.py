import pytest
from contracts.beam import BeamCreateContract, Point3DModel
from cadia_engine.engine import CadIAEngine
from fake_cadwork.adapter import FakeCadwork
from contracts.plan import Operation, Plan


def test_fake_cadwork_lifecycle_execution():
    engine = CadIAEngine()
    fake_cw = FakeCadwork()
    
    contract = BeamCreateContract(
        width=200.0,
        height=400.0,
        p1=Point3DModel(x=0, y=0, z=0),
        p2=Point3DModel(x=8000, y=0, z=0),
        p3=Point3DModel(x=0, y=200, z=0),
        color_id=5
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
    assert fake_cw.elements[element_id]["color_id"] == 5
    assert fake_cw.execution_log[-1]["color_id"] == 5
    assert all(entry["mode"] == "SIMULATION" for entry in fake_cw.execution_log)
    
    # 4. Delete elements
    fake_cw.delete_elements([element_id])
    assert fake_cw.elements[element_id]["deleted"] is True
    
    with pytest.raises(ValueError):
        fake_cw.get_element_cadwork_guid(element_id)


def test_plan_simulation_rejects_tampering_and_duplicates():
    engine = CadIAEngine()
    fake = FakeCadwork()
    beam = BeamCreateContract(width=100, height=200, material="GL24h", p1=Point3DModel(),
                              p2=Point3DModel(x=1000), p3=Point3DModel(z=1))
    plan = Plan(plan_id="p", project_id="project", operations=[
        Operation(operation_id="o", idempotency_key="p:o", parameters=beam),
    ])
    result = engine.validate_plan(plan)
    invalid = {**result, "parameters": {**result["parameters"], "width": 0}}
    with pytest.raises(ValueError):
        fake.execute_plan(invalid)
    assert fake.elements == {}
    element_id = fake.execute_plan(result)
    assert fake.elements[element_id]["width"] == 100
    assert fake.elements[element_id]["material"] == "GL24h"
    assert all(entry["mode"] == "SIMULATION" for entry in fake.execution_log)
    with pytest.raises(ValueError):
        fake.execute_plan(result)
    assert len(fake.elements) == 1
    with pytest.raises(ValueError):
        fake.delete_elements([element_id, 999])
    assert not fake.elements[element_id]["deleted"]
    with pytest.raises(TypeError):
        fake.set_color([element_id], [256, 0, 0])
    assert fake.elements[element_id]["color_id"] is None


def test_simulation_no_color_and_zero_color_id():
    engine = CadIAEngine()
    fake = FakeCadwork()
    no_color = BeamCreateContract(width=100, height=200, p1=Point3DModel(),
                                  p2=Point3DModel(x=1000), p3=Point3DModel(z=1))
    first = fake.execute_plan(engine.validate_beam(no_color))
    assert fake.elements[first]["color_id"] is None
    assert all(entry["function"] != "set_color" for entry in fake.execution_log)
    color_zero = BeamCreateContract(width=100, height=200, color_id=0,
                                    p1=Point3DModel(y=1000),
                                    p2=Point3DModel(x=1000, y=1000),
                                    p3=Point3DModel(y=1000, z=1))
    second = fake.execute_plan(engine.validate_beam(color_zero))
    assert fake.elements[second]["color_id"] == 0
    assert fake.execution_log[-1]["color_id"] == 0


def test_short_beam_warning_is_recorded_in_simulation():
    fake = FakeCadwork()
    element_id = fake.create_rectangular_beam_points(
        200, 400, {"x": 0, "y": 0, "z": 0}, {"x": 1, "y": 0, "z": 0},
        {"x": 0, "y": 0, "z": 1},
    )
    assert element_id in fake.elements
    assert fake.execution_log[-1]["mode"] == "SIMULATION"
    assert fake.execution_log[-1]["warnings"][0]["code"] == "W_SECTION_EXCEEDS_LENGTH"


def test_p1_comparison_reference_beam_is_simulated():
    engine = CadIAEngine()
    fake = FakeCadwork()
    beam = BeamCreateContract(
        width=200, height=400,
        p1=Point3DModel(), p2=Point3DModel(y=3000), p3=Point3DModel(z=100),
        material=None,
    )
    result = engine.validate_beam(beam)
    assert result["status"] == "success"
    element_id = fake.execute_plan(result)
    element = fake.elements[element_id]
    assert (element["width"], element["height"]) == (200, 400)
    assert element["p1"] == {"x": 0.0, "y": 0.0, "z": 0.0}
    assert element["p2"] == {"x": 0.0, "y": 3000.0, "z": 0.0}
    assert engine.compute_beam_box(beam).axes[0] == pytest.approx((0, 1, 0))
    assert all(entry["mode"] == "SIMULATION" for entry in fake.execution_log)
