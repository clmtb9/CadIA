from typing import Literal

from pydantic import BaseModel, ConfigDict
from contracts.beam import BeamCreateContract

from cadia_engine.engine import CadIAEngine
from cadia_core.provider import AIProvider, CoreResponse


class CoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str
    project_id: str = "project_local"


class CoreResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: Literal["create_beam", "unsupported", "clarification", "ai_unavailable"]
    plan_status: Literal["draft", "needs_clarification", "validated", "invalid"]
    message: str
    proposed_plan: BeamCreateContract | None = None
    hypotheses: list[str] = []
    execution_mode: Literal["SIMULATION"] = "SIMULATION"


class CadIACore:
    """Orchestrates provider output and deterministic Engine validation."""

    def __init__(self, provider: AIProvider, engine: CadIAEngine) -> None:
        self.provider = provider
        self.engine = engine

    def propose(self, request: CoreRequest) -> CoreResult:
        response: CoreResponse = self.provider.propose(
            request.message,
            {"project_id": request.project_id, "execution_mode": "SIMULATION"},
        )
        if response.needs_clarification and response.proposed_beam is None:
            return CoreResult(
                intent="clarification",
                plan_status="needs_clarification",
                message=response.message,
                hypotheses=list(response.hypotheses),
            )

        if response.proposed_beam is None:
            fallback_intent: Literal["unsupported", "ai_unavailable", "clarification"]
            if response.intent == "ai_unavailable":
                fallback_intent = "ai_unavailable"
            elif response.intent == "clarification":
                fallback_intent = "clarification"
            elif response.intent == "unsupported":
                fallback_intent = "unsupported"
            else:
                fallback_intent = "unsupported"
            return CoreResult(
                intent=fallback_intent,
                plan_status="needs_clarification" if response.needs_clarification else "invalid",
                message=response.message,
                hypotheses=list(response.hypotheses),
            )

        validation = self.engine.validate_beam(response.proposed_beam)
        if validation["status"] != "success":
            return CoreResult(
                intent="create_beam",
                plan_status="invalid",
                message=validation["message"],
                proposed_plan=response.proposed_beam,
                hypotheses=list(response.hypotheses),
            )

        return CoreResult(
            intent="create_beam",
            plan_status="needs_clarification" if response.needs_clarification else "validated",
            message=response.message,
            proposed_plan=response.proposed_beam,
            hypotheses=list(response.hypotheses),
        )
