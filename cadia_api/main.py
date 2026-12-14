from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional
import uuid
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from sqlalchemy import func

from contracts.beam import BeamCreateContract
from cadia_engine.engine import CadIAEngine
from fake_cadwork.adapter import FakeCadwork, PartialSimulationError
from cadia_api.auth import get_current_user_id
from cadia_core.core import CadIACore, CoreRequest
from cadia_core.provider import DeterministicProvider, GeminiProvider
from cadia_api.storage import AIUsage, Conversation, PlanRecord, Project, get_db, init_db

app = FastAPI(title="CadIA Local API", version="2.0.0")

# Global instances for local session state (Phase 4)
engine = CadIAEngine()
fake_cw = FakeCadwork()
gemini_provider = GeminiProvider(model="gemini-3.5-flash-lite")
provider_name = os.environ.get("CADIA_PROVIDER", "gemini").lower()
provider = DeterministicProvider() if provider_name == "deterministic" else (
    gemini_provider if gemini_provider.api_key else DeterministicProvider()
)
cadia_core = CadIACore(provider=provider, engine=engine)


class ChatRequest(BaseModel):
    message: str
    project_id: str = "project_local"
    conversation_id: Optional[str] = None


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


class UsageResponse(BaseModel):
    period_start: str
    request_count: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    quota_request_limit: int
    quota_token_limit: int
    quota_budget_usd: float
    requests_per_minute_limit: int


init_db()


def _env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError as exc:
        raise RuntimeError(f"Configuration invalide : {name}") from exc
    if parsed < 0:
        raise RuntimeError(f"Configuration invalide : {name}")
    return parsed


def _env_float(name: str, default: float) -> float:
    value = os.environ.get(name)
    if value is None:
        return default
    try:
        parsed = float(value)
    except ValueError as exc:
        raise RuntimeError(f"Configuration invalide : {name}") from exc
    if parsed < 0:
        raise RuntimeError(f"Configuration invalide : {name}")
    return parsed


def _quota_limits() -> dict[str, float | int]:
    return {
        "requests": _env_int("CADIA_MONTHLY_REQUEST_LIMIT", 100),
        "tokens": _env_int("CADIA_MONTHLY_TOKEN_LIMIT", 100_000),
        "budget": _env_float("CADIA_MONTHLY_BUDGET_USD", 5.0),
        "rpm": _env_int("CADIA_REQUESTS_PER_MINUTE", 20),
        "input_rate": _env_float("CADIA_INPUT_USD_PER_MILLION", 0.10),
        "output_rate": _env_float("CADIA_OUTPUT_USD_PER_MILLION", 0.40),
    }


def _usage_totals(db: Session, user_id: str, project_id: str | None, since: datetime) -> dict[str, float | int]:
    query = db.query(
        func.count(AIUsage.id),
        func.coalesce(func.sum(AIUsage.input_tokens), 0),
        func.coalesce(func.sum(AIUsage.output_tokens), 0),
        func.coalesce(func.sum(AIUsage.estimated_cost_usd), 0.0),
    ).filter(
        AIUsage.user_id == user_id,
        AIUsage.created_at >= since,
    )
    if project_id is not None:
        query = query.filter(AIUsage.project_id == project_id)
    count, input_tokens, output_tokens, cost = query.one()
    return {
        "requests": int(count),
        "input_tokens": int(input_tokens),
        "output_tokens": int(output_tokens),
        "cost": float(cost),
    }


def _check_quota(db: Session, user_id: str, project_id: str) -> None:
    limits = _quota_limits()
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    minute_start = now - timedelta(minutes=1)

    for scope_project in (project_id, None):
        totals = _usage_totals(db, user_id, scope_project, month_start)
        if totals["requests"] >= int(limits["requests"]):
            raise HTTPException(status_code=429, detail={
                "error_code": "E_QUOTA_EXCEEDED",
                "message": "Limite mensuelle d'appels IA dépassée.",
                "execution_mode": "SIMULATION",
            })
        if totals["input_tokens"] + totals["output_tokens"] >= int(limits["tokens"]):
            raise HTTPException(status_code=429, detail={
                "error_code": "E_QUOTA_EXCEEDED",
                "message": "Limite mensuelle de jetons IA dépassée.",
                "execution_mode": "SIMULATION",
            })
        if totals["cost"] >= float(limits["budget"]):
            raise HTTPException(status_code=429, detail={
                "error_code": "E_QUOTA_EXCEEDED",
                "message": "Budget mensuel IA dépassé.",
                "execution_mode": "SIMULATION",
            })

    minute_count = db.query(func.count(AIUsage.id)).filter(
        AIUsage.user_id == user_id,
        AIUsage.project_id == project_id,
        AIUsage.created_at >= minute_start,
    ).scalar()
    if int(minute_count or 0) >= int(limits["rpm"]):
        raise HTTPException(status_code=429, detail={
            "error_code": "E_QUOTA_EXCEEDED",
            "message": "Limite d'appels IA par minute dépassée.",
            "execution_mode": "SIMULATION",
        })


def _estimate_usage(
    db: Session,
    user_id: str,
    project_id: str,
    mode: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    status: str,
) -> AIUsage:
    limits = _quota_limits()
    cost = (
        input_tokens * float(limits["input_rate"]) / 1_000_000
        + output_tokens * float(limits["output_rate"]) / 1_000_000
    )
    usage = AIUsage(
        id=f"usage-{uuid.uuid4()}",
        user_id=user_id,
        project_id=project_id,
        model=model,
        mode=mode,
        input_tokens=max(0, input_tokens),
        output_tokens=max(0, output_tokens),
        estimated_cost_usd=round(cost, 8),
        status=status,
    )
    db.add(usage)
    db.commit()
    return usage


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


@app.get("/api/projects/{project_id}/conversations", response_model=list[ConversationResponse])
def list_conversations(
    project_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id, Project.user_id == user_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Projet introuvable.")
    conversations = db.query(Conversation).filter(
        Conversation.project_id == project_id,
        Conversation.user_id == user_id,
    ).order_by(Conversation.created_at.desc()).limit(100).all()
    return [
        ConversationResponse(id=item.id, project_id=item.project_id, title=item.title)
        for item in conversations
    ]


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


def _persist_conversation_message(
    db: Session,
    user_id: str,
    project_id: str,
    conversation_id: str | None,
    role: str,
    content: str,
) -> list[dict[str, str]]:
    if not conversation_id:
        return []
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.project_id == project_id,
        Conversation.user_id == user_id,
    ).first()
    if conversation is None:
        return []
    if role not in ("user", "assistant"):
        raise HTTPException(status_code=422, detail="Rôle de message invalide.")
    messages = json.loads(conversation.messages_json)
    messages.append({"role": role, "content": content[:20_000]})
    conversation.messages_json = json.dumps(messages, ensure_ascii=False)
    db.commit()
    return messages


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


@app.get("/api/usage")
def get_usage(
    project_id: str = "project_local",
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    limits = _quota_limits()
    totals = _usage_totals(db, user_id, project_id, month_start)
    return UsageResponse(
        period_start=month_start.isoformat(),
        request_count=int(totals["requests"]),
        input_tokens=int(totals["input_tokens"]),
        output_tokens=int(totals["output_tokens"]),
        estimated_cost_usd=round(float(totals["cost"]), 8),
        quota_request_limit=int(limits["requests"]),
        quota_token_limit=int(limits["tokens"]),
        quota_budget_usd=float(limits["budget"]),
        requests_per_minute_limit=int(limits["rpm"]),
    )


@app.get("/api/quota")
def get_quota(
    project_id: str = "project_local",
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    limits = _quota_limits()
    totals = _usage_totals(db, user_id, project_id, month_start)
    return {
        "period_start": month_start.isoformat(),
        "project_id": project_id,
        "requests": {
            "used": totals["requests"],
            "limit": int(limits["requests"]),
            "remaining": max(0, int(limits["requests"]) - totals["requests"]),
        },
        "tokens": {
            "used": totals["input_tokens"] + totals["output_tokens"],
            "limit": int(limits["tokens"]),
            "remaining": max(0, int(limits["tokens"]) - totals["input_tokens"] - totals["output_tokens"]),
        },
        "estimated_budget_usd": {
            "used": round(float(totals["cost"]), 8),
            "limit": float(limits["budget"]),
            "remaining": max(0.0, float(limits["budget"]) - float(totals["cost"])),
        },
    }


def _provider_usage(request_text: str, result_message: str) -> tuple[int, int]:
    usage = getattr(cadia_core.provider, "last_usage", {})
    input_tokens = int(usage.get("input_tokens", 0))
    output_tokens = int(usage.get("output_tokens", 0))
    if input_tokens <= 0:
        input_tokens = max(1, len(request_text) // 4)
    if output_tokens <= 0:
        output_tokens = max(1, len(result_message) // 4)
    return input_tokens, output_tokens


@app.post("/api/chat", response_model=ChatResponse)
def chat_endpoint(
    req: ChatRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    project_id = req.project_id[:128] if req.project_id else "project_local"
    _check_quota(db, user_id, project_id)
    _persist_conversation_message(
        db, user_id, project_id, req.conversation_id, "user", req.message
    )
    result = cadia_core.propose(CoreRequest(message=req.message, project_id=project_id))
    input_tokens, output_tokens = _provider_usage(req.message, result.message)
    model = getattr(cadia_core.provider, "model", "deterministic")
    _estimate_usage(
        db,
        user_id,
        project_id,
        "chat",
        str(model),
        input_tokens,
        output_tokens,
        "success" if result.plan_status in ("validated", "needs_clarification") else "failed",
    )
    response_message = result.message
    _persist_conversation_message(
        db, user_id, project_id, req.conversation_id, "assistant", response_message
    )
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
def chat_stream(
    req: ChatRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    project_id = req.project_id[:128] if req.project_id else "project_local"
    _check_quota(db, user_id, project_id)
    _persist_conversation_message(
        db, user_id, project_id, req.conversation_id, "user", req.message
    )

    def events():
        yield "event: status\ndata: " + json.dumps(
            {"message": "Analyse en cours", "execution_mode": "SIMULATION"},
            ensure_ascii=False,
        ) + "\n\n"
        try:
            for fragment in cadia_core.stream_propose(
                CoreRequest(message=req.message, project_id=project_id)
            ):
                payload = json.dumps({"text": fragment}, ensure_ascii=False)
                yield "event: delta\ndata: " + payload + "\n\n"
        except RuntimeError as exc:
            input_tokens, output_tokens = _provider_usage(req.message, str(exc))
            model = getattr(cadia_core.provider, "model", "deterministic")
            _estimate_usage(
                db,
                user_id,
                project_id,
                "stream",
                str(model),
                input_tokens,
                output_tokens,
                "failed",
            )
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

        input_tokens, output_tokens = _provider_usage(req.message, result.message)
        model = getattr(cadia_core.provider, "model", "deterministic")
        _estimate_usage(
            db,
            user_id,
            project_id,
            "stream",
            str(model),
            input_tokens,
            output_tokens,
            "success" if result.plan_status in ("validated", "needs_clarification") else "failed",
        )
        _persist_conversation_message(
            db,
            user_id,
            project_id,
            req.conversation_id,
            "assistant",
            result.message,
        )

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
