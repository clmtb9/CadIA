from contracts.beam import BeamCreateContract, Point3DModel
from cadia_engine.engine import CadIAEngine
from contracts.plan import Operation, Plan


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


def beam(start, end, orientation, width=100, height=200):
    return BeamCreateContract.model_validate({
        "width": width, "height": height, "p1": start, "p2": end, "p3": orientation,
    })


def test_collision_threshold_and_contact():
    engine = CadIAEngine()
    first = beam({}, {"x": 1000}, {"z": 1})
    engine.record_executed_beam(first)
    for offset in (100, 99.5, 99.51):
        candidate = beam({"y": offset}, {"x": 1000, "y": offset}, {"y": offset, "z": 1})
        assert engine.validate_beam(candidate)["status"] == "success"
    candidate = beam({"y": 99.49}, {"x": 1000, "y": 99.49}, {"y": 99.49, "z": 1})
    assert engine.validate_beam(candidate)["status"] == "error"


def test_oriented_boxes_do_not_confuse_aabb_overlap_with_collision():
    engine = CadIAEngine()
    first = beam({}, {"x": 1000, "y": 1000}, {"z": 1})
    engine.record_executed_beam(first)
    parallel = beam({"x": -90, "y": 90}, {"x": 910, "y": 1090},
                    {"x": -90, "y": 90, "z": 1})
    assert engine.validate_beam(parallel)["status"] == "success"
    crossing = beam({"x": 500, "y": 400}, {"x": 500, "y": 600},
                    {"x": 500, "y": 400, "z": 1})
    assert engine.validate_beam(crossing)["status"] == "error"


def test_duplicate_is_rejected_even_for_thin_beams():
    engine = CadIAEngine()
    thin = beam({}, {"x": 1000}, {"z": 1}, width=0.1)
    engine.record_executed_beam(thin)
    assert engine.validate_beam(thin)["status"] == "error"


def test_long_thin_beams_with_different_orientations_are_not_duplicates():
    engine = CadIAEngine()
    first = beam({"x": -50000}, {"x": 50000}, {"x": -50000, "z": 1},
                 width=0.1)
    rotated = beam({"x": -50000, "y": -0.1}, {"x": 50000, "y": 0.1},
                   {"x": -50000, "y": -0.1, "z": 1}, width=0.1)
    first_box = engine.compute_beam_box(first)
    rotated_box = engine.compute_beam_box(rotated)
    assert not first_box.coincides(rotated_box)
    assert not rotated_box.coincides(first_box)
    engine.record_executed_beam(first)
    assert engine.validate_beam(rotated)["status"] == "success"


def test_collision_is_symmetric_for_inclined_and_vertical_beams():
    engine = CadIAEngine()
    inclined = beam({"x": -1000, "z": -1000}, {"x": 1000, "z": 1000},
                    {"x": -1000, "y": 1, "z": -1000})
    vertical = beam({"z": -500}, {"z": 500}, {"x": 1, "z": -500})
    a = engine.compute_beam_box(inclined)
    b = engine.compute_beam_box(vertical)
    assert a.intersects(b)
    assert b.intersects(a)


def test_one_beam_plan_validation_does_not_change_state():
    engine = CadIAEngine()
    piece = beam({}, {"z": 1000}, {"x": 1})
    plan = Plan(plan_id="p1", project_id="project", operations=[
        Operation(operation_id="o1", idempotency_key="p1:o1", parameters=piece),
    ])
    result = engine.validate_plan(plan)
    assert result["status"] == "success"
    assert result["operation_id"] == "o1"
    assert engine.existing_boxes == []
