import math

import pytest
from contracts.beam import BeamCreateContract, Point3DModel
from cadia_engine.engine import CadIAEngine
from contracts.plan import Operation, Plan
from hypothesis import given, settings, strategies as st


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


@pytest.mark.parametrize("base", [0.0, -999_999_000.0, 999_998_000.0])
@pytest.mark.parametrize("inclined", [False, True])
@pytest.mark.parametrize(("penetration", "expected"), [(0.49, "success"), (0.51, "error")])
def test_collision_threshold_near_coordinate_limits(base, inclined, penetration, expected):
    y_end = base + (1000 if inclined else 0)
    offset = (100 - penetration) * (math.sqrt(2) if inclined else 1)
    first = beam({"x": base, "y": base, "z": base},
                 {"x": base + 1000, "y": y_end, "z": base},
                 {"x": base, "y": base, "z": base + 1})
    candidate = beam({"x": base, "y": base + offset, "z": base},
                     {"x": base + 1000, "y": y_end + offset, "z": base},
                     {"x": base, "y": base + offset, "z": base + 1})
    engine = CadIAEngine()
    engine.record_executed_beam(first)
    assert engine.validate_beam(candidate)["status"] == expected


@settings(database=None, deadline=None)
@given(angle=st.integers(min_value=-180, max_value=180),
       penetration=st.sampled_from([0.0, 0.49, 0.51, 1.0]))
def test_rotated_parallel_beams_respect_collision_threshold(angle, penetration):
    import math

    theta = math.radians(angle)
    dx, dy = 1000 * math.cos(theta), 1000 * math.sin(theta)
    shift_x = -(100 - penetration) * math.sin(theta)
    shift_y = (100 - penetration) * math.cos(theta)
    first = beam({}, {"x": dx, "y": dy}, {"z": 1})
    second = beam({"x": shift_x, "y": shift_y},
                  {"x": shift_x + dx, "y": shift_y + dy},
                  {"x": shift_x, "y": shift_y, "z": 1})
    engine = CadIAEngine()
    engine.record_executed_beam(first)
    assert (engine.validate_beam(second)["status"] == "error") == (penetration > 0.5)


def test_short_beam_warns_without_blocking():
    engine = CadIAEngine()
    short = beam({}, {"x": 1}, {"z": 1}, width=200, height=400)
    result = engine.validate_beam(short)
    assert result["status"] == "success"
    assert result["warnings"][0]["code"] == "W_SECTION_EXCEEDS_LENGTH"
    assert result["warnings"][0]["severity"] == "warning"
    same_length = beam({}, {"x": 400}, {"z": 1}, width=200, height=400)
    assert engine.validate_beam(same_length)["warnings"] == []


@settings(database=None, deadline=None)
@given(angle=st.integers(min_value=-360, max_value=360),
       offset_x=st.integers(min_value=-1000, max_value=1000),
       offset_y=st.integers(min_value=-1000, max_value=1000))
def test_collision_is_symmetric_under_rotation_and_translation(angle, offset_x, offset_y):
    import math

    engine = CadIAEngine()
    theta = math.radians(angle)
    x, y = 1000 * math.cos(theta), 1000 * math.sin(theta)
    first = beam({}, {"x": 1000}, {"z": 1})
    second = beam({"x": offset_x, "y": offset_y},
                  {"x": offset_x + x, "y": offset_y + y},
                  {"x": offset_x, "y": offset_y, "z": 1})
    a = engine.compute_beam_box(first)
    b = engine.compute_beam_box(second)
    assert a.intersects(b) == b.intersects(a)


@settings(database=None, deadline=None, max_examples=200)
@given(angle=st.integers(min_value=-180, max_value=180),
       axis=st.sampled_from([(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 2, 3), (1, -1, 2)]),
       offset=st.sampled_from([-110, -90, 90, 110]))
def test_common_3d_rotation_preserves_beam_dimensions_and_collision(angle, axis, offset):
    length = math.hypot(*axis)
    ux, uy, uz = (value / length for value in axis)
    theta = math.radians(angle)
    cosine, sine = math.cos(theta), math.sin(theta)

    def rotate(x, y, z):
        dot = ux * x + uy * y + uz * z
        return {
            "x": x * cosine + (uy * z - uz * y) * sine + ux * dot * (1 - cosine),
            "y": y * cosine + (uz * x - ux * z) * sine + uy * dot * (1 - cosine),
            "z": z * cosine + (ux * y - uy * x) * sine + uz * dot * (1 - cosine),
        }

    first = beam(rotate(0, 0, 0), rotate(1000, 0, 0), rotate(0, 0, 1))
    second = beam(rotate(0, offset, 0), rotate(1000, offset, 0), rotate(0, offset, 1))
    engine = CadIAEngine()
    box = engine.compute_beam_box(first)
    assert box.half_lengths == pytest.approx((500, 50, 100))
    engine.record_executed_beam(first)
    assert (engine.validate_beam(second)["status"] == "error") == (abs(offset) == 90)


@settings(database=None, deadline=None)
@given(offset_x=st.integers(min_value=-1100, max_value=1100),
       offset_y=st.integers(min_value=-250, max_value=250),
       shift_x=st.integers(min_value=-10000, max_value=10000),
       shift_y=st.integers(min_value=-10000, max_value=10000))
def test_collision_is_unchanged_by_common_translation(offset_x, offset_y, shift_x, shift_y):
    engine = CadIAEngine()
    first = beam({}, {"x": 1000}, {"z": 1})
    second = beam({"x": offset_x, "y": offset_y},
                  {"x": offset_x + 1000, "y": offset_y},
                  {"x": offset_x, "y": offset_y, "z": 1})
    translated_first = beam({"x": shift_x, "y": shift_y},
                            {"x": shift_x + 1000, "y": shift_y},
                            {"x": shift_x, "y": shift_y, "z": 1})
    translated_second = beam({"x": offset_x + shift_x, "y": offset_y + shift_y},
                             {"x": offset_x + shift_x + 1000, "y": offset_y + shift_y},
                             {"x": offset_x + shift_x, "y": offset_y + shift_y, "z": 1})
    assert engine.compute_beam_box(first).intersects(engine.compute_beam_box(second)) == (
        engine.compute_beam_box(translated_first).intersects(
            engine.compute_beam_box(translated_second))
    )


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


def test_near_duplicate_is_rejected_even_when_boxes_do_not_overlap():
    engine = CadIAEngine()
    first = beam({}, {"x": 1000}, {"z": 1}, width=0.001)
    shifted = beam({"y": 0.006}, {"x": 1000, "y": 0.006}, {"y": 0.006, "z": 1},
                   width=0.001)
    engine.record_executed_beam(first)
    assert engine.validate_beam(shifted)["status"] == "error"


@pytest.mark.parametrize("base", [0.0, -999_999_000.0, 999_998_000.0])
def test_duplicate_center_tolerance_near_coordinate_limits(base):
    below = base + 0.01
    above = math.nextafter(below, math.inf)
    assert below - base <= 0.01 < above - base
    first = beam({"x": base, "y": base, "z": base},
                 {"x": base + 1000, "y": base, "z": base},
                 {"x": base, "y": base, "z": base + 1}, width=0.001)
    engine = CadIAEngine()
    engine.record_executed_beam(first)
    for y, expected in ((below, "error"), (above, "success")):
        candidate = beam({"x": base, "y": y, "z": base},
                         {"x": base + 1000, "y": y, "z": base},
                         {"x": base, "y": y, "z": base + 1}, width=0.001)
        assert engine.validate_beam(candidate)["status"] == expected


def test_parallel_filter_handles_overlapping_aabbs_without_hiding_collisions():
    engine = CadIAEngine()
    first = beam({}, {"x": 100000, "y": 100000}, {"z": 1}, width=1, height=10)
    separate = beam({"y": 3}, {"x": 100000, "y": 100003}, {"y": 3, "z": 1},
                    width=1, height=10)
    overlap = beam({"y": 0.5}, {"x": 100000, "y": 100000.5}, {"y": 0.5, "z": 1},
                   width=1, height=10)
    first_box = engine.compute_beam_box(first)
    separate_box = engine.compute_beam_box(separate)
    overlap_box = engine.compute_beam_box(overlap)
    assert first_box.aabb_may_overlap(separate_box)
    assert first_box.parallel_separated(separate_box)
    assert not first_box.intersects(separate_box)
    assert not first_box.parallel_separated(overlap_box)
    assert first_box.intersects(overlap_box)
    engine.existing_boxes.append(first_box)
    assert not engine.check_collision(separate_box)
    assert engine.check_collision(overlap_box)


@settings(database=None, deadline=None, max_examples=300)
@given(angle=st.integers(min_value=-180, max_value=180),
       offset_x=st.integers(min_value=-1500, max_value=1500),
       offset_y=st.integers(min_value=-1500, max_value=1500),
       offset_z=st.integers(min_value=-300, max_value=300),
       slope=st.integers(min_value=-500, max_value=500))
def test_broad_phase_matches_unfiltered_collision_checks(angle, offset_x, offset_y, offset_z, slope):
    import math

    engine = CadIAEngine()
    theta = math.radians(angle)
    first = beam({}, {"x": 1000}, {"z": 1})
    second = beam({"x": offset_x, "y": offset_y, "z": offset_z},
                  {"x": offset_x + 1000 * math.cos(theta),
                   "y": offset_y + 1000 * math.sin(theta), "z": offset_z + slope},
                  {"x": offset_x, "y": offset_y, "z": offset_z + 1})
    a = engine.compute_beam_box(first)
    b = engine.compute_beam_box(second)
    engine.existing_boxes.append(a)
    assert engine.check_collision(b) == (a.coincides(b) or a.intersects(b))
    engine.existing_boxes[:] = [b]
    assert engine.check_collision(a) == (b.coincides(a) or b.intersects(a))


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
