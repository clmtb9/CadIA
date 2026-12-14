from typing import Literal
from typing import Iterator
import json

from pydantic import BaseModel, ConfigDict
from contracts.beam import BeamCreateContract, Point3DModel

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
        self.last_result: CoreResult | None = None

    def stream_propose(self, request: CoreRequest) -> Iterator[str]:
        """Yield provider fragments, then expose the final result through last_result."""
        streamed_text = ""
        stream_method = getattr(self.provider, "stream_propose", None)
        if stream_method is None:
            yield json.dumps({"intent": "ai_unavailable", "message": "Streaming non pris en charge."})
            self.last_result = CoreResult(
                intent="ai_unavailable",
                plan_status="needs_clarification",
                message="Streaming non pris en charge.",
            )
            return

        for fragment in stream_method(
            request.message,
            {"project_id": request.project_id, "execution_mode": "SIMULATION"},
        ):
            streamed_text += fragment
            if len(streamed_text) > 20_000:
                raise RuntimeError("E_PAYLOAD_TOO_LARGE: réponse IA dépassant 20 Ko")
            yield fragment

        try:
            result = json.loads(streamed_text)
        except json.JSONDecodeError:
            self.last_result = CoreResult(
                intent="ai_unavailable",
                plan_status="invalid",
                message="E_AI_INVALID_OUTPUT: sortie IA non JSON après streaming.",
            )
            return

        intent = result.get("intent")
        if intent == "create_beam":
            try:
                beam = BeamCreateContract(
                    width=float(result["width_mm"]),
                    height=float(result["height_mm"]),
                    p1=Point3DModel(x=0.0, y=0.0, z=0.0),
                    p2=Point3DModel(x=float(result["length_mm"]), y=0.0, z=0.0),
                    p3=Point3DModel(x=0.0, y=float(result["width_mm"]), z=0.0),
                    material=str(result.get("material") or "C24"),
                )
            except (KeyError, ValueError, TypeError) as exc:
                self.last_result = CoreResult(
                    intent="ai_unavailable",
                    plan_status="invalid",
                    message=f"E_AI_INVALID_OUTPUT: {exc}",
                )
                return

            validation = self.engine.validate_beam(beam)
            if validation["status"] != "success":
                self.last_result = CoreResult(
                    intent="create_beam",
                    plan_status="invalid",
                    message=validation["message"],
                    proposed_plan=beam,
                    hypotheses=[str(item) for item in result.get("hypotheses", [])],
                )
            else:
                self.last_result = CoreResult(
                    intent="create_beam",
                    plan_status="needs_clarification" if result.get("needs_clarification") else "validated",
                    message="Plan proposé en streaming. Vérifiez les hypothèses.",
                    proposed_plan=beam,
                    hypotheses=[str(item) for item in result.get("hypotheses", [])],
                )
            return

        self.last_result = CoreResult(
            intent="clarification" if intent != "ai_unavailable" else "ai_unavailable",
            plan_status="needs_clarification",
            message=str(result.get("message", "Informations insuffisantes.")),
            hypotheses=[str(item) for item in result.get("hypotheses", [])],
        )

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
