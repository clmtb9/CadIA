from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional
import uuid
import hashlib
import json
from datetime import datetime, timezone

from contracts.beam import BeamCreateContract
from cadia_engine.engine import CadIAEngine
from fake_cadwork.adapter import FakeCadwork, PartialSimulationError
from cadia_api.auth import get_current_user_id
from cadia_core.core import CadIACore, CoreRequest
from cadia_core.provider import DeterministicProvider, GeminiProvider
from cadia_api.storage import Conversation, PlanRecord, Project, get_db, init_db

app = FastAPI(title="CadIA Local API", version="2.0.0")

# Global instances for local session state (Phase 4)
engine = CadIAEngine()
fake_cw = FakeCadwork()
gemini_provider = GeminiProvider(model="gemini-3.5-flash-lite")
provider = gemini_provider if gemini_provider.api_key else DeterministicProvider()
cadia_core = CadIACore(provider=provider, engine=engine)


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    intent: str
    proposed_plan: Optional[BeamCreateContract] = None
    message: str
    user_id: str
    execution_mode: str = "SIMULATION"
    plan_status: str = "needs_clarification"
    hypotheses: list[str] = []


class ProjectCreate(BaseModel):
    name: str
    units: str = "mm"


class ProjectResponse(BaseModel):
    id: str
    name: str
    units: str


class ConversationCreate(BaseModel):
    title: str = "Nouvelle conversation"


class ConversationResponse(BaseModel):
    id: str
    project_id: str
    title: str


class PlanCreate(BaseModel):
    project_id: str
    beam: BeamCreateContract


class PlanResponse(BaseModel):
    id: str
    project_id: str
    plan_hash: str
    plan_status: str
    beam: BeamCreateContract


class PlanApproval(BaseModel):
    approved_by: str
    signature: Optional[str] = None


class ConversationMessage(BaseModel):
    role: str
    content: str


init_db()


@app.post("/api/projects", response_model=ProjectResponse)
def create_project(
    payload: ProjectCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    project = Project(
        id=f"project-{uuid.uuid4()}",
        user_id=user_id,
        name=payload.name.strip(),
        units=payload.units,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse(id=project.id, name=project.name, units=project.units)


@app.get("/api/projects", response_model=list[ProjectResponse])
def list_projects(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    projects = db.query(Project).filter(Project.user_id == user_id).order_by(Project.created_at.desc()).all()
    return [ProjectResponse(id=item.id, name=item.name, units=item.units) for item in projects]


@app.post("/api/projects/{project_id}/conversations", response_model=ConversationResponse)
def create_conversation(
    project_id: str,
    payload: ConversationCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id, Project.user_id == user_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Projet introuvable.")
    conversation = Conversation(
        id=f"conversation-{uuid.uuid4()}",
        project_id=project.id,
        user_id=user_id,
        title=payload.title.strip(),
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return ConversationResponse(id=conversation.id, project_id=conversation.project_id, title=conversation.title)


def _plan_hash(beam: BeamCreateContract) -> str:
    canonical = beam.model_dump_json(include={"width", "height", "p1", "p2", "p3", "material", "color_id"})
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@app.post("/api/plans", response_model=PlanResponse)
def create_plan(
    payload: PlanCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(
        Project.id == payload.project_id,
        Project.user_id == user_id,
    ).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Projet introuvable.")
    validation = engine.validate_beam(payload.beam)
    if validation["status"] != "success":
        raise HTTPException(status_code=400, detail=validation["message"])
    plan_id = f"plan-{uuid.uuid4()}"
    record = PlanRecord(
        id=plan_id,
        project_id=payload.project_id,
        user_id=user_id,
        plan_hash=_plan_hash(payload.beam),
        plan_json=payload.beam.model_dump_json(),
        status="validated",
        approval_json="{}",
    )
    db.add(record)
    db.commit()
    return PlanResponse(
        id=plan_id,
        project_id=payload.project_id,
        plan_hash=record.plan_hash,
        plan_status="validated",
        beam=payload.beam,
    )


@app.put("/api/plans/{plan_id}", response_model=PlanResponse)
def update_plan(
    plan_id: str,
    payload: BeamCreateContract,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    record = db.query(PlanRecord).filter(PlanRecord.id == plan_id, PlanRecord.user_id == user_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Plan introuvable.")
    validation = engine.validate_beam(payload)
    if validation["status"] != "success":
        raise HTTPException(status_code=400, detail=validation["message"])
    record.plan_json = payload.model_dump_json()
    record.plan_hash = _plan_hash(payload)
    record.status = "validated"
    record.approval_json = "{}"
    record.updated_at = datetime.now(timezone.utc)
    db.commit()
    return PlanResponse(
        id=record.id,
        project_id=record.project_id,
        plan_hash=record.plan_hash,
        plan_status="validated",
        beam=payload,
    )


@app.post("/api/plans/{plan_id}/approve", response_model=PlanResponse)
def approve_plan(
    plan_id: str,
    approval: PlanApproval,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    record = db.query(PlanRecord).filter(PlanRecord.id == plan_id, PlanRecord.user_id == user_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Plan introuvable.")
    if not approval.approved_by.strip():
        raise HTTPException(status_code=422, detail="Le signataire local est requis.")
    record.status = "approved"
    record.approval_json = json.dumps({
        "approved_by": approval.approved_by.strip(),
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "signature": approval.signature or "SIMULATION_LOCAL",
    }, ensure_ascii=False)
    record.updated_at = datetime.now(timezone.utc)
    db.commit()
    beam = BeamCreateContract.model_validate_json(record.plan_json)
    return PlanResponse(
        id=record.id,
        project_id=record.project_id,
        plan_hash=record.plan_hash,
        plan_status="approved",
        beam=beam,
    )


@app.post("/api/projects/{project_id}/conversations/{conversation_id}/messages")
def append_conversation_message(
    project_id: str,
    conversation_id: str,
    payload: ConversationMessage,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.project_id == project_id,
        Conversation.user_id == user_id,
    ).first()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation introuvable.")
    messages = json.loads(conversation.messages_json)
    if payload.role not in ("user", "assistant"):
        raise HTTPException(status_code=422, detail="Rôle de message invalide.")
    messages.append({"role": payload.role, "content": payload.content[:20_000]})
    conversation.messages_json = json.dumps(messages, ensure_ascii=False)
    db.commit()
    return {"messages": messages}


@app.get("/api/projects/{project_id}/conversations/{conversation_id}/messages")
def read_conversation_messages(
    project_id: str,
    conversation_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.project_id == project_id,
        Conversation.user_id == user_id,
    ).first()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation introuvable.")
    return {"messages": json.loads(conversation.messages_json)}


@app.get("/health")
def health_check():
    return {"status": "ok", "phase": "phase 2", "execution_mode": "SIMULATION"}


@app.post("/api/chat", response_model=ChatResponse)
def chat_endpoint(req: ChatRequest, user_id: str = Depends(get_current_user_id)):
    result = cadia_core.propose(CoreRequest(message=req.message, project_id="project_local"))
    if result.plan_status != "needs_clarification":
        return ChatResponse(
            intent=result.intent,
            proposed_plan=result.proposed_plan,
            message=f"{result.message} Utilisateur local : {user_id}.",
            user_id=user_id,
            plan_status=result.plan_status,
            hypotheses=result.hypotheses,
        )
    return ChatResponse(
        intent="clarification",
        proposed_plan=None,
        message=f"{result.message} Utilisateur local : {user_id}.",
        user_id=user_id,
        plan_status=result.plan_status,
        hypotheses=result.hypotheses,
    )


@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest, user_id: str = Depends(get_current_user_id)):
    def events():
        yield "event: status\ndata: " + json.dumps(
            {"message": "Analyse en cours", "execution_mode": "SIMULATION"},
            ensure_ascii=False,
        ) + "\n\n"
        try:
            for fragment in cadia_core.stream_propose(
                CoreRequest(message=req.message, project_id="project_local")
            ):
                payload = json.dumps({"text": fragment}, ensure_ascii=False)
                yield "event: delta\ndata: " + payload + "\n\n"
        except RuntimeError as exc:
            payload = json.dumps({
                "error_code": "E_AI_INVALID_OUTPUT" if "INVALID_OUTPUT" in str(exc)
                else "E_AI_UNAVAILABLE",
                "message": str(exc),
                "execution_mode": "SIMULATION",
            }, ensure_ascii=False)
            yield "event: error\ndata: " + payload + "\n\n"
            return

        result = cadia_core.last_result
        if result is None:
            payload = json.dumps({
                "error_code": "E_AI_INVALID_OUTPUT",
                "message": "Aucun résultat final n'a été produit.",
                "execution_mode": "SIMULATION",
            }, ensure_ascii=False)
            yield "event: error\ndata: " + payload + "\n\n"
            return

        payload = json.dumps({
            "intent": result.intent,
            "proposed_plan": result.proposed_plan.model_dump(mode="json") if result.proposed_plan else None,
            "message": result.message,
            "user_id": user_id,
            "execution_mode": "SIMULATION",
            "plan_status": result.plan_status,
            "hypotheses": result.hypotheses,
        }, ensure_ascii=False)
        yield "event: final\ndata: " + payload + "\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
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
