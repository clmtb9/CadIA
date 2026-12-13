import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from contracts.beam import BeamCreateContract, Point3DModel
from contracts.generate import generate
from contracts.plan import Approval, Message, Operation, OperationResult, Plan


def test_beam_contract_valid():
    contract = BeamCreateContract(
        width=200.0,
        height=400.0,
        p1=Point3DModel(x=0, y=0, z=0),
        p2=Point3DModel(x=8000, y=0, z=0),
        p3=Point3DModel(x=0, y=200, z=0),
        material="C24",
        color_id=5
    )
    assert contract.width == 200.0
    assert contract.height == 400.0
    assert contract.schema_version == "2.0.0"
    assert contract.color_id == 5


def test_beam_contract_invalid_dimensions():
    with pytest.raises(Exception):
        BeamCreateContract(
            width=-100.0,
            height=400.0,
            p1=Point3DModel(),
            p2=Point3DModel(x=1000),
            p3=Point3DModel(y=100)
        )


@pytest.mark.parametrize("changes", [
    {"color_id": "5"}, {"color_id": True}, {"color_id": [5, 6, 7]},
    {"color_rgb": [120, 100, 80]}, {"schema_version": "1.0.0"},
])
def test_beam_contract_rejects_invalid_or_old_color_format(changes):
    data = {"width": 100, "height": 200, "p1": {}, "p2": {"x": 1000}, "p3": {"z": 1}}
    data.update(changes)
    with pytest.raises(ValidationError):
        BeamCreateContract.model_validate(data)


@pytest.mark.parametrize("changes", [
    {"width": 0},
    {"height": float("inf")},
    {"width": float("nan")},
    {"p1": {"x": float("nan")}},
    {"p2": {"x": 0}},
    {"p3": {"x": 500}},
    {"p1": {"x": 1e10}},
    {"schema_version": "3.0.0"},
])
def test_invalid_beam_geometry_is_rejected(changes):
    data = {"width": 100, "height": 200, "p1": {}, "p2": {"x": 1000}, "p3": {"z": 1}}
    data.update(changes)
    with pytest.raises(ValidationError):
        BeamCreateContract.model_validate(data)


@pytest.mark.parametrize(("length", "accepted"), [
    (0.009999, False), (0.01, False), (0.010001, True),
])
def test_beam_length_around_minimum(length, accepted):
    data = {"width": 1, "height": 1, "p1": {}, "p2": {"x": length}, "p3": {"z": 1}}
    if accepted:
        BeamCreateContract.model_validate(data)
    else:
        with pytest.raises(ValidationError, match="longueur"):
            BeamCreateContract.model_validate(data)


@pytest.mark.parametrize(("distance", "accepted"), [
    (0.009999, False), (0.01, False), (0.010001, True),
])
def test_beam_orientation_point_distance_around_minimum(distance, accepted):
    data = {"width": 1, "height": 1, "p1": {}, "p2": {"x": 1000}, "p3": {"z": distance}}
    if accepted:
        BeamCreateContract.model_validate(data)
    else:
        with pytest.raises(ValidationError, match="distinct"):
            BeamCreateContract.model_validate(data)


@pytest.mark.parametrize(("distance", "accepted"), [
    (0.009999, False), (0.01, False), (0.010001, True),
])
def test_beam_orientation_around_minimum_perpendicular_distance(distance, accepted):
    data = {"width": 1, "height": 1, "p1": {}, "p2": {"x": 1000},
            "p3": {"x": 1000, "z": distance}}
    if accepted:
        BeamCreateContract.model_validate(data)
    else:
        with pytest.raises(ValidationError, match="colinéaire"):
            BeamCreateContract.model_validate(data)


@pytest.mark.parametrize("base", [-999_999_000.0, 999_998_000.0])
@pytest.mark.parametrize("threshold", ["length", "orientation"])
def test_minimum_geometry_at_large_coordinates(base, threshold):
    below = base + 0.01
    above = math.nextafter(below, math.inf)
    assert below - base <= 0.01 < above - base
    data = {"width": 1, "height": 1, "p1": {"x": base, "z": base},
            "p2": {"x": base + 1000, "z": base},
            "p3": {"x": base + 1000, "z": base + 1}}
    point, coordinate = ("p2", "x") if threshold == "length" else ("p3", "z")
    data[point][coordinate] = below
    with pytest.raises(ValidationError):
        BeamCreateContract.model_validate(data)
    data[point][coordinate] = above
    BeamCreateContract.model_validate(data)


@pytest.mark.parametrize("limit", [-1e9, 1e9])
def test_coordinate_limits_accept_boundary_and_reject_next_float(limit):
    direction = 1 if limit > 0 else -1
    data = {"width": 1, "height": 1, "p1": {"x": limit},
            "p2": {"x": limit - direction * 1000}, "p3": {"x": limit, "z": 1}}
    BeamCreateContract.model_validate(data)
    data["p1"]["x"] = math.nextafter(limit, math.copysign(math.inf, limit))
    with pytest.raises(ValidationError):
        BeamCreateContract.model_validate(data)


def test_plan_requires_one_supported_operation():
    beam = BeamCreateContract(width=100, height=200, p1=Point3DModel(),
                              p2=Point3DModel(x=1000), p3=Point3DModel(z=1))
    operation = Operation(operation_id="op1", idempotency_key="plan1:op1", parameters=beam)
    plan = Plan(plan_id="plan1", project_id="project1", operations=[operation])
    assert plan.operations[0].parameters == beam
    with pytest.raises(ValidationError):
        Plan(plan_id="plan1", project_id="project1", operations=[operation, operation])
    with pytest.raises(ValidationError):
        Operation.model_validate({**operation.model_dump(), "operation": "delete_elements"})


def test_approved_plan_requires_hash_and_nonempty_approval():
    beam = BeamCreateContract(width=100, height=200, p1=Point3DModel(),
                              p2=Point3DModel(x=1000), p3=Point3DModel(z=1))
    operation = Operation(operation_id="op", idempotency_key="p:op", parameters=beam)
    approval = Approval(approved_by="user", approved_at=datetime.now(timezone.utc),
                        expires_at=datetime.now(timezone.utc), signature="signature")
    base = {"plan_id": "p", "project_id": "project", "operations": [operation], "status": "approved"}
    for changes in ({}, {"plan_hash": "hash"}, {"approval": approval},
                    {"plan_hash": " ", "approval": approval},
                    {"plan_hash": "hash", "approval": approval.model_copy(update={"signature": ""})}):
        with pytest.raises(ValidationError):
            Plan.model_validate({**base, **changes})
    approved = Plan.model_validate({**base, "plan_hash": "hash", "approval": approval})
    assert approved.status == "approved"
    with pytest.raises(ValidationError):
        approved.approval = None
    with pytest.raises(ValidationError):
        approval.signature = ""
    draft = Plan.model_validate({**base, "status": "draft"})
    with pytest.raises(ValidationError):
        draft.status = "approved"
    assert draft.status == "draft"


def test_generated_json_schema_matches_approved_plan_presence_rules():
    beam = BeamCreateContract(width=100, height=200, p1=Point3DModel(),
                              p2=Point3DModel(x=1000), p3=Point3DModel(z=1))
    operation = Operation(operation_id="op", idempotency_key="p:op", parameters=beam)
    approval = Approval(approved_by="user", approved_at=datetime.now(timezone.utc),
                        expires_at=datetime.now(timezone.utc), signature="signature")
    base = {"plan_id": "p", "project_id": "project", "operations": [operation.model_dump(mode="json")]}
    approval_data = approval.model_dump(mode="json")
    cases = [
        ({**base}, True),
        ({**base, "status": "draft", "plan_hash": None, "approval": None}, True),
        ({**base, "status": "draft", "plan_hash": " ", "approval": approval_data}, True),
        ({**base, "status": "approved"}, False),
        ({**base, "status": "approved", "plan_hash": "hash"}, False),
        ({**base, "status": "approved", "approval": approval_data}, False),
        ({**base, "status": "approved", "plan_hash": None, "approval": approval_data}, False),
        ({**base, "status": "approved", "plan_hash": "", "approval": approval_data}, False),
        ({**base, "status": "approved", "plan_hash": " \t", "approval": approval_data}, False),
        ({**base, "status": "approved", "plan_hash": "\u0085", "approval": approval_data}, False),
        ({**base, "status": "approved", "plan_hash": "hash", "approval": None}, False),
        ({**base, "status": "approved", "plan_hash": "hash",
          "approval": {key: value for key, value in approval_data.items() if key != "signature"}}, False),
        ({**base, "status": "approved", "plan_hash": "hash",
          "approval": {key: value for key, value in approval_data.items() if key != "approved_by"}}, False),
        ({**base, "status": "approved", "plan_hash": "hash",
          "approval": {**approval_data, "approved_by": "\u001c"}}, False),
        ({**base, "status": "approved", "plan_hash": "hash",
          "approval": {**approval_data, "signature": ""}}, False),
        ({**base, "status": "approved", "plan_hash": "\ufeff", "approval": approval_data}, True),
        ({**base, "status": "approved", "plan_hash": "hash", "approval": approval_data}, True),
    ]
    schema_path = Path(__file__).resolve().parents[1] / "contracts" / "generated" / "protocol.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    full_validator = Draft202012Validator(schema, format_checker=FormatChecker())
    plan_schema = {"$ref": "#/$defs/Plan", "$defs": schema["$defs"]}
    Draft202012Validator.check_schema(plan_schema)
    validator = Draft202012Validator(plan_schema, format_checker=FormatChecker())
    standalone_schema = Plan.model_json_schema()
    Draft202012Validator.check_schema(standalone_schema)
    standalone_validator = Draft202012Validator(standalone_schema, format_checker=FormatChecker())
    for data, expected in cases:
        assert validator.is_valid(data) == expected
        assert standalone_validator.is_valid(data) == expected
        envelope = {
            "message": {"message_id": "m", "correlation_id": "c", "type": "plan",
                        "sent_at": "2026-12-13T20:00:00Z", "payload": data},
            "plan": data,
            "result": {"operation_id": "op", "status": "failed", "error_code": "E_VALIDATION_FAILED"},
        }
        assert full_validator.is_valid(envelope) == expected
        try:
            Plan.model_validate(data)
            python_valid = True
        except ValidationError:
            python_valid = False
        assert python_valid == expected


def test_json_schemas_match_operation_result_rules():
    schema_path = Path(__file__).resolve().parents[1] / "contracts" / "generated" / "protocol.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    standalone = OperationResult.model_json_schema()
    Draft202012Validator.check_schema(standalone)
    result_schema = {"$ref": "#/$defs/OperationResult", "$defs": schema["$defs"]}
    validators = [
        Draft202012Validator(standalone),
        Draft202012Validator(result_schema),
    ]
    full_validator = Draft202012Validator(schema, format_checker=FormatChecker())
    plan = {
        "plan_id": "p", "project_id": "project",
        "operations": [{"operation_id": "op", "idempotency_key": "p:op",
                        "parameters": {"width": 100, "height": 200, "p1": {},
                                       "p2": {"x": 1000}, "p3": {"z": 1}}}],
    }
    message = {"message_id": "m", "correlation_id": "c", "type": "plan",
               "sent_at": "2026-12-13T20:00:00Z", "payload": plan}
    cases = [
        ({"status": "succeeded", "cadwork_ids": [1]}, True),
        ({"status": "succeeded", "cadwork_ids": [1], "error_code": None}, True),
        ({"status": "succeeded"}, False),
        ({"status": "succeeded", "cadwork_ids": []}, False),
        ({"status": "succeeded", "cadwork_ids": None}, False),
        ({"status": "succeeded", "cadwork_ids": [1], "error_code": ""}, False),
        ({"status": "succeeded", "cadwork_ids": [1], "error_code": "ERROR"}, False),
        ({"status": "failed"}, False),
        ({"status": "failed", "error_code": None}, False),
        ({"status": "failed", "error_code": ""}, False),
        ({"status": "failed", "error_code": " "}, True),
        ({"status": "failed", "error_code": "ERROR", "cadwork_ids": [1]}, True),
        ({"status": "result_unknown"}, False),
        ({"status": "result_unknown", "error_code": ""}, False),
        ({"status": "result_unknown", "error_code": "UNKNOWN"}, True),
        ({"error_code": "ERROR"}, False),
    ]
    for fields, expected in cases:
        result = {"operation_id": "op", **fields}
        for validator in validators:
            assert validator.is_valid(result) == expected, result
        assert full_validator.is_valid({"message": message, "plan": plan, "result": result}) == expected, result
        if expected:
            OperationResult.model_validate(result)
        else:
            with pytest.raises(ValidationError):
                OperationResult.model_validate(result)


def test_json_schemas_match_message_payload_type():
    schema_path = Path(__file__).resolve().parents[1] / "contracts" / "generated" / "protocol.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    standalone = Message.model_json_schema()
    Draft202012Validator.check_schema(standalone)
    message_schema = {"$ref": "#/$defs/Message", "$defs": schema["$defs"]}
    validators = [
        Draft202012Validator(standalone, format_checker=FormatChecker()),
        Draft202012Validator(message_schema, format_checker=FormatChecker()),
    ]
    full_validator = Draft202012Validator(schema, format_checker=FormatChecker())
    plan = {
        "plan_id": "p", "project_id": "project",
        "operations": [{"operation_id": "op", "idempotency_key": "p:op",
                        "parameters": {"width": 100, "height": 200, "p1": {},
                                       "p2": {"x": 1000}, "p3": {"z": 1}}}],
    }
    result = {"operation_id": "op", "status": "failed", "error_code": "ERROR"}
    cases = [
        ("plan", plan, True),
        ("operation_result", result, True),
        ("plan", result, False),
        ("operation_result", plan, False),
        ("plan", {**plan, "operation_id": "op"}, False),
        ("operation_result", {**result, "plan_id": "p"}, False),
        ("plan", {**plan, "status": "approved"}, False),
        ("operation_result", {"operation_id": "op", "status": "failed"}, False),
        ("plan", None, False),
        ("unknown", plan, False),
    ]
    for message_type, payload, expected in cases:
        message = {"message_id": "m", "correlation_id": "c", "type": message_type,
                   "sent_at": "2026-12-13T20:00:00Z", "payload": payload}
        for validator in validators:
            assert validator.is_valid(message) == expected, message
        assert full_validator.is_valid({"message": message, "plan": plan, "result": result}) == expected, message
        if expected:
            Message.model_validate(message)
        else:
            with pytest.raises(ValidationError):
                Message.model_validate(message)


def test_generated_contracts_are_up_to_date():
    root = Path(__file__).resolve().parents[1] / "contracts" / "generated"
    schema, types = generate()
    assert (root / "protocol.schema.json").read_text(encoding="utf-8") == schema
    assert (root / "protocol.ts").read_text(encoding="utf-8") == types


def test_result_and_message_must_not_disguise_failure():
    with pytest.raises(ValidationError):
        OperationResult(operation_id="op", status="succeeded")
    with pytest.raises(ValidationError):
        OperationResult(operation_id="op", status="failed")
    result = OperationResult(operation_id="op", status="failed", error_code="E_VALIDATION_FAILED")
    with pytest.raises(ValidationError):
        Message(message_id="m", correlation_id="c", type="plan",
                sent_at=datetime.now(timezone.utc), payload=result)


def test_old_plan_and_protocol_versions_are_rejected():
    beam = BeamCreateContract(width=100, height=200, p1=Point3DModel(),
                              p2=Point3DModel(x=1000), p3=Point3DModel(z=1))
    operation = Operation(operation_id="op", idempotency_key="p:op", parameters=beam)
    with pytest.raises(ValidationError):
        Plan.model_validate({"schema_version": "1.0.0", "plan_id": "p",
                             "project_id": "project", "operations": [operation.model_dump()]})
    result = OperationResult(operation_id="op", status="failed", error_code="E_VALIDATION_FAILED")
    with pytest.raises(ValidationError):
        Message.model_validate({"protocol_version": "1.0.0", "message_id": "m",
                                "correlation_id": "c", "type": "operation_result",
                                "sent_at": datetime.now(timezone.utc), "payload": result.model_dump()})
