import pytest
from datetime import datetime, timezone
from pathlib import Path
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
