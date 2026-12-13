from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from contracts.beam import BeamCreateContract

# Match Python's str.strip() whitespace rather than ECMAScript's different \s set.
_NON_BLANK_PATTERN = (
    r"[^\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680"
    r"\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]"
)


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Approval(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    approved_by: str
    approved_at: datetime
    expires_at: datetime
    signature: str


class Operation(ContractModel):
    operation_id: str = Field(min_length=1)
    operation: Literal["create_beam"] = "create_beam"
    idempotency_key: str = Field(min_length=1)
    unit: Literal["mm"] = "mm"
    parameters: BeamCreateContract
    execution_status: Literal["proposed", "succeeded", "failed", "result_unknown"] = "proposed"


class Plan(ContractModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        json_schema_extra={
            "allOf": [{
                "if": {"properties": {"status": {"const": "approved"}}, "required": ["status"]},
                "then": {
                    "required": ["plan_hash", "approval"],
                    "properties": {
                        "plan_hash": {"type": "string", "pattern": _NON_BLANK_PATTERN},
                        "approval": {
                            "type": "object",
                            "properties": {
                                "approved_by": {"type": "string", "pattern": _NON_BLANK_PATTERN},
                                "signature": {"type": "string", "pattern": _NON_BLANK_PATTERN},
                            },
                        },
                    },
                },
            }],
        },
    )

    schema_version: Literal["2.0.0"] = "2.0.0"
    plan_id: str = Field(min_length=1)
    plan_hash: Optional[str] = None
    project_id: str = Field(min_length=1)
    base_snapshot_hash: Optional[str] = None
    hypotheses: list[str] = Field(default_factory=list)
    operations: list[Operation] = Field(min_length=1, max_length=1)
    status: Literal["draft", "validated", "approved", "executed", "failed"] = "draft"
    approval: Optional[Approval] = None

    @model_validator(mode="after")
    def validate_approved_plan(self) -> "Plan":
        if self.status == "approved":
            if (not self.plan_hash or not self.plan_hash.strip() or self.approval is None
                    or not self.approval.approved_by.strip() or not self.approval.signature.strip()):
                raise ValueError("Un plan approuvé exige un hash et une approbation renseignés")
        return self


class OperationResult(ContractModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "if": {"properties": {"status": {"const": "succeeded"}}, "required": ["status"]},
            "then": {
                "required": ["cadwork_ids"],
                "properties": {
                    "cadwork_ids": {"minItems": 1},
                    "error_code": {"type": "null"},
                },
            },
            "else": {
                "required": ["error_code"],
                "properties": {"error_code": {"type": "string", "minLength": 1}},
            },
        },
    )

    operation_id: str
    status: Literal["succeeded", "failed", "result_unknown"]
    execution_mode: Literal["SIMULATION"] = "SIMULATION"
    cadwork_ids: list[int] = Field(default_factory=list)
    error_code: Optional[str] = None
    error_detail: Optional[str] = None
    duration_ms: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_result(self) -> "OperationResult":
        if self.status == "succeeded" and (not self.cadwork_ids or self.error_code is not None):
            raise ValueError("Un succès simulé exige un identifiant et aucune erreur")
        if self.status != "succeeded" and not self.error_code:
            raise ValueError("Un résultat non réussi exige un code d'erreur")
        return self


class Message(ContractModel):
    # The payload union forbids extra fields, so these required keys distinguish its members.
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "if": {"properties": {"type": {"const": "plan"}}, "required": ["type"]},
            "then": {"properties": {"payload": {"required": ["plan_id"]}}},
            "else": {"properties": {"payload": {"required": ["operation_id"]}}},
        },
    )

    protocol_version: Literal["2.0.0"] = "2.0.0"
    message_id: str = Field(min_length=1)
    correlation_id: str = Field(min_length=1)
    type: Literal["plan", "operation_result"]
    sent_at: datetime
    payload: Plan | OperationResult

    @model_validator(mode="after")
    def validate_payload(self) -> "Message":
        if ((self.type == "plan" and not isinstance(self.payload, Plan))
                or (self.type == "operation_result" and not isinstance(self.payload, OperationResult))):
            raise ValueError("Le contenu ne correspond pas au type de message")
        return self


class ContractSchemas(ContractModel):
    message: Message
    plan: Plan
    result: OperationResult
