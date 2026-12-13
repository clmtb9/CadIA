from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional

from contracts.beam import BeamCreateContract, Point3DModel
from cadia_engine.engine import CadIAEngine
from fake_cadwork.adapter import FakeCadwork, PartialSimulationError
from cadia_api.auth import get_current_user_id

app = FastAPI(title="CadIA Local API", version="2.0.0")

# Global instances for local session state (Phase 4)
engine = CadIAEngine()
fake_cw = FakeCadwork()


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    intent: str
    proposed_plan: Optional[BeamCreateContract] = None
    message: str
    user_id: str


@app.get("/health")
def health_check():
    return {"status": "ok", "phase": "squelette de démonstration"}


@app.post("/api/chat", response_model=ChatResponse)
def chat_endpoint(req: ChatRequest, user_id: str = Depends(get_current_user_id)):
    msg = req.message.lower()
    if "poutre" in msg or "mètres" in msg or "section" in msg:
        plan = BeamCreateContract(
            width=200.0,
            height=400.0,
            p1=Point3DModel(x=0.0, y=0.0, z=0.0),
            p2=Point3DModel(x=8000.0, y=0.0, z=0.0),
            p3=Point3DModel(x=0.0, y=200.0, z=0.0),
            material="C24"
        )
        return ChatResponse(
            intent="create_beam",
            proposed_plan=plan,
            message=f"Plan généré avec succès pour l'utilisateur {user_id}. Vérifiez les hypothèses et approuvez pour exécution.",
            user_id=user_id
        )
    return ChatResponse(
        intent="unknown",
        proposed_plan=None,
        message=f"Je n'ai pas compris la demande (utilisateur {user_id}). Essayez 'Crée une poutre de 8 mètres, section 200 × 400'.",
        user_id=user_id
    )


@app.post("/api/plan/validate")
def validate_plan(contract: BeamCreateContract, user_id: str = Depends(get_current_user_id)):
    result = engine.validate_beam(contract)
    if result["status"] == "error":
        raise HTTPException(status_code=400, detail=result["message"])
    return {"status": "validated", "user_id": user_id, "engine_result": result}


@app.post("/api/execute")
def execute_plan(contract: BeamCreateContract, user_id: str = Depends(get_current_user_id)):
    result = engine.validate_beam(contract)
    if result["status"] == "error":
        raise HTTPException(status_code=400, detail=result["message"])
    
    try:
        element_id = fake_cw.execute_plan(result)
        try:
            guid = fake_cw.get_element_cadwork_guid(element_id)
        except ValueError as exc:
            raise PartialSimulationError(element_id, "lecture du GUID") from exc
    except PartialSimulationError as exc:
        raise HTTPException(status_code=500, detail={
            "status": "result_unknown",
            "error_code": "E_SIMULATION_PARTIAL_EXECUTION",
            "execution_mode": "SIMULATION",
            "simulated_element_id": exc.element_id,
            "message": (
                f"Création simulée non confirmée après {exc.step}. "
                "L'état de l'Engine n'a pas été mis à jour ; ne pas relancer sans réconciliation."
            ),
        }) from exc
    engine.record_executed_beam(contract)
    
    return {
        "status": "executed",
        "execution_mode": "SIMULATION",
        "user_id": user_id,
        "element_id": element_id,
        "cadwork_guid": guid,
        "warnings": result["warnings"],
        "execution_log": fake_cw.execution_log[-1]
    }
