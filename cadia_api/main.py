from fastapi import Body, FastAPI, HTTPException, Depends, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional
import importlib.util
from pathlib import Path
import uuid
import hashlib
import json
import os
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy import func

from contracts.beam import BeamCreateContract
from cadia_engine.engine import CadIAEngine
from cadia_link.transport import (
    FilePluginTransport,
    TransportError,
    ensure_shared_bridge_token,
)
from fake_cadwork.adapter import FakeCadwork, PartialSimulationError
from cadia_api.auth import (
    extract_bearer_token,
    get_current_user_id,
    hash_password,
    hash_token,
    is_auth_required,
    issue_session_token,
    scrub_identifying_data,
    validate_email,
    validate_password,
    verify_password,
)
from cadia_core.core import CadIACore, CoreRequest
from cadia_core.provider import DeterministicProvider, GeminiProvider
from cadia_api.storage import (
    AIUsage,
    AuditLog,
    Conversation,
    ExecutionRecord,
    LinkDevice,
    PlanRecord,
    Project,
    UserAccount,
    UserSession,
    get_db,
    init_db,
)

app = FastAPI(title="CadIA API", version="2.0.0")


def _sanitize_correlation_id(raw: Optional[str]) -> str:
    if raw:
        cleaned = "".join(ch for ch in raw.strip() if ch.isalnum() or ch in "-_.:")[:128]
        if cleaned:
            return cleaned
    return f"corr-{uuid.uuid4()}"


@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    corr_id = _sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
    request.state.correlation_id = corr_id
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = corr_id
    return response


def _correlation_id_from_request(request: Optional[Request]) -> str:
    if request is not None:
        corr = getattr(request.state, "correlation_id", None)
        if isinstance(corr, str) and corr:
            return corr
    return f"corr-{uuid.uuid4()}"


def _record_audit(
    db: Session,
    user_id: str,
    action: str,
    correlation_id: str,
    project_id: Optional[str] = None,
    detail: Optional[dict[str, object]] = None,
) -> AuditLog:
    safe_detail = {}
    if detail:
        for key, val in detail.items():
            lowered = key.lower()
            if any(secret_word in lowered for secret_word in ("password", "secret", "token", "api_key")):
                continue
            safe_detail[key] = val
    entry = AuditLog(
        id=f"audit-{uuid.uuid4()}",
        user_id=user_id,
        project_id=project_id,
        action=action[:64],
        correlation_id=correlation_id[:128],
        detail_json=json.dumps(safe_detail, ensure_ascii=False),
    )
    db.add(entry)
    db.commit()
    return entry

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
    base_snapshot_hash: Optional[str] = None
    expected_document: Optional[str] = None
    capture_snapshot: bool = False


class PlanResponse(BaseModel):
    id: str
    project_id: str
    plan_hash: str
    plan_status: str
    beam: BeamCreateContract
    base_snapshot_hash: Optional[str] = None
    expected_document: Optional[str] = None


class BatchExecutionRequest(BaseModel):
    expected_snapshot_hash: Optional[str] = None
    expected_document: Optional[str] = None
    active_document: Optional[str] = None
    cadwork_connected: bool = True
    marker_attribute: int = 2


class ReconcileRequest(BaseModel):
    confirm_readback: bool = False
    marker_attribute: int = 2


class RollbackRequest(BaseModel):
    confirm_delete: bool = False
    force_modified: bool = False
    marker_attribute: int = 2


class CadworkBridgeExecuteRequest(BaseModel):
    expected_snapshot_hash: Optional[str] = None
    expected_document: Optional[str] = None
    marker_attribute: int = 2
    timeout_seconds: float = 5.0


class MultiOperationBatchRequest(BaseModel):
    project_id: str
    operations: list[dict[str, object]]
    chunk_size: int = 2
    stop_after_chunk: Optional[int] = None
    marker_attribute: int = 2


class PlanApproval(BaseModel):
    approved_by: str
    signature: Optional[str] = None


class ConversationMessage(BaseModel):
    role: str
    content: str


class LinkPairRequest(BaseModel):
    device_id: str
    label: str = "Poste Windows Cadwork"


class LinkHeartbeatRequest(BaseModel):
    client_time: Optional[str] = None
    device_id: Optional[str] = None


class LinkHelloRequest(BaseModel):
    protocol_version: str
    link_version: str
    cadwork_version: str
    embedded_python: str
    device_id: str | None
    capabilities: list[str]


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


class AuthRegisterRequest(BaseModel):
    email: str
    password: str
    display_name: str = "Dessinateur"
    accept_terms: bool = False


class AuthLoginRequest(BaseModel):
    email: str
    password: str


class AuthPreferencesRequest(BaseModel):
    accept_terms: Optional[bool] = None
    privacy_no_pii_mode: Optional[bool] = None
    monthly_request_limit: Optional[int] = None
    monthly_token_limit: Optional[int] = None
    monthly_budget_usd: Optional[float] = None


init_db()

LINK_TOKENS: dict[str, str] = {}
LINK_HELLO: dict[str, dict[str, object]] = {}
LINK_TRANSPORT_JOBS: dict[str, dict[str, object]] = {}
PLAN_BASE_SNAPSHOTS: dict[str, str] = {}
PLAN_EXPECTED_DOCUMENTS: dict[str, str] = {}
BATCH_STOP_REQUESTS: set[str] = set()


def _load_plugin_module():
    plugin_path = Path(__file__).resolve().parents[1] / "cadwork_plugin" / "src" / "plugin.py"
    spec = importlib.util.spec_from_file_location("cadia_plugin_runtime", plugin_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Impossible de charger cadwork_plugin/src/plugin.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_plugin_runtime = _load_plugin_module()


def _bridge_directory() -> Path:
    configured = os.environ.get("CADIA_BRIDGE_DIR")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[1] / "phase3" / "transport" / "live_bridge"


def _read_bridge_status() -> dict[str, object]:
    status_path = _bridge_directory() / "bridge_status.json"
    if not status_path.exists():
        return {
            "connected": False,
            "status": "offline",
            "execution_mode": "SIMULATION",
            "cadwork_version": None,
            "updated_at": None,
        }
    raw_text: str | None = None
    for _ in range(8):
        try:
            raw_text = status_path.read_text(encoding="utf-8")
            break
        except PermissionError:
            import time as _time
            _time.sleep(0.015)
        except OSError:
            break
    if raw_text is None:
        return {
            "connected": False,
            "status": "offline",
            "execution_mode": "SIMULATION",
            "cadwork_version": None,
            "updated_at": None,
        }
    try:
        raw = json.loads(raw_text)
    except json.JSONDecodeError:
        return {
            "connected": False,
            "status": "offline",
            "execution_mode": "SIMULATION",
            "cadwork_version": None,
            "updated_at": None,
        }
    if not isinstance(raw, dict) or raw.get("status") != "listening":
        return {
            "connected": False,
            "status": str(raw.get("status", "stopped")) if isinstance(raw, dict) else "offline",
            "execution_mode": "SIMULATION",
            "cadwork_version": raw.get("cadwork_version") if isinstance(raw, dict) else None,
            "updated_at": raw.get("updated_at") if isinstance(raw, dict) else None,
        }
    updated_raw = raw.get("updated_at")
    fresh = False
    if isinstance(updated_raw, str):
        try:
            updated_dt = datetime.fromisoformat(updated_raw.replace("Z", "+00:00"))
            if updated_dt.tzinfo is None:
                updated_dt = updated_dt.replace(tzinfo=timezone.utc)
            age_seconds = (datetime.now(timezone.utc) - updated_dt).total_seconds()
            fresh = age_seconds <= 6.0
        except ValueError:
            fresh = False
    return {
        "connected": fresh,
        "status": "listening" if fresh else "stale",
        "execution_mode": "CADWORK" if fresh else "SIMULATION",
        "cadwork_version": raw.get("cadwork_version"),
        "document_name": raw.get("document_name"),
        "token_authenticated": bool(raw.get("token_authenticated", False)),
        "updated_at": updated_raw,
    }


def _send_live_bridge_command(
    command: dict[str, object],
    timeout_seconds: float = 5.0,
) -> dict[str, object]:
    status = _read_bridge_status()
    if not status["connected"]:
        raise HTTPException(status_code=503, detail={
            "error_code": "E_CADWORK_NOT_CONNECTED",
            "message": "Pont Cadwork hors ligne : lancez P3-06 dans CADIA_LAUNCHER sur Cadwork 2025.",
            "execution_mode": "SIMULATION",
        })
    bridge_dir = _bridge_directory()
    transport = FilePluginTransport(bridge_dir)
    bridge_token = ensure_shared_bridge_token(bridge_dir)
    authenticated_cmd = {"bridge_token": bridge_token, **command}
    try:
        message_id = transport.enqueue(authenticated_cmd)
        response = transport.poll_response(message_id, timeout_seconds=timeout_seconds)
    except TransportError as exc:
        raise HTTPException(status_code=502, detail={
            "error_code": "E_PLUGIN_PROTOCOL_MISMATCH",
            "message": str(exc),
            "execution_mode": "CADWORK",
        }) from exc
    if response.get("error_code") != "E_TIMEOUT":
        transport.acknowledge(message_id)
    return response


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


def _quota_limits_for_user(db: Session, user_id: str) -> dict[str, float | int]:
    limits = dict(_quota_limits())
    account = db.query(UserAccount).filter(UserAccount.id == user_id).first()
    if account is not None:
        if account.monthly_request_limit is not None:
            limits["requests"] = int(account.monthly_request_limit)
        if account.monthly_token_limit is not None:
            limits["tokens"] = int(account.monthly_token_limit)
        if account.monthly_budget_usd is not None:
            limits["budget"] = float(account.monthly_budget_usd)
    return limits


def _should_scrub_pii(db: Session, user_id: str) -> bool:
    forced = os.environ.get("CADIA_FORCE_NO_PII", "false").strip().lower() in ("1", "true", "yes")
    if forced:
        return True
    account = db.query(UserAccount).filter(UserAccount.id == user_id).first()
    if account is not None:
        return bool(account.privacy_no_pii_mode)
    return False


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
    limits = _quota_limits_for_user(db, user_id)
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


def _backup_checksum(content: dict[str, object]) -> str:
    canonical = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class ProjectImportRequest(BaseModel):
    schema_version: str
    exported_at: Optional[str] = None
    checksum_sha256: Optional[str] = None
    project: dict[str, object]
    conversations: list[dict[str, object]] = []
    plans: list[dict[str, object]] = []
    executions: list[dict[str, object]] = []


@app.get("/api/projects/{project_id}/export")
def export_project_backup(
    project_id: str,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id, Project.user_id == user_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Projet introuvable.",
        })
    conversations = (
        db.query(Conversation)
        .filter(Conversation.project_id == project.id, Conversation.user_id == user_id)
        .order_by(Conversation.created_at.asc())
        .all()
    )
    plans = (
        db.query(PlanRecord)
        .filter(PlanRecord.project_id == project.id, PlanRecord.user_id == user_id)
        .order_by(PlanRecord.created_at.asc())
        .all()
    )
    plan_ids = [item.id for item in plans]
    executions = (
        db.query(ExecutionRecord)
        .filter(ExecutionRecord.plan_id.in_(plan_ids))
        .order_by(ExecutionRecord.created_at.asc())
        .all()
        if plan_ids
        else []
    )
    core_content: dict[str, object] = {
        "schema_version": "4.0.0",
        "project": {
            "id": project.id,
            "name": project.name,
            "units": project.units,
            "created_at": project.created_at.isoformat() if project.created_at else None,
        },
        "conversations": [
            {
                "id": conv.id,
                "title": conv.title,
                "messages": json.loads(conv.messages_json),
                "created_at": conv.created_at.isoformat() if conv.created_at else None,
            }
            for conv in conversations
        ],
        "plans": [
            {
                "id": pl.id,
                "plan_hash": pl.plan_hash,
                "beam": json.loads(pl.plan_json),
                "status": pl.status,
                "created_at": pl.created_at.isoformat() if pl.created_at else None,
            }
            for pl in plans
        ],
        "executions": [
            {
                "id": ex.id,
                "plan_id": ex.plan_id,
                "operation_id": ex.operation_id,
                "idempotency_key": ex.idempotency_key,
                "status": ex.status,
                "snapshot_hash": ex.snapshot_hash,
                "cadwork_ids": json.loads(ex.cadwork_ids_json),
                "error_code": ex.error_code,
            }
            for ex in executions
        ],
    }
    checksum = _backup_checksum(core_content)
    _record_audit(
        db,
        user_id=user_id,
        action="project.exported",
        correlation_id=_correlation_id_from_request(request),
        project_id=project.id,
        detail={
            "conversations": len(conversations),
            "plans": len(plans),
            "executions": len(executions),
            "checksum_sha256": checksum,
        },
    )
    return {
        **core_content,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "checksum_sha256": checksum,
    }


@app.post("/api/projects/import")
def import_project_backup(
    payload: ProjectImportRequest,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    if payload.schema_version != "4.0.0":
        raise HTTPException(status_code=422, detail={
            "error_code": "E_SCHEMA_VERSION_UNSUPPORTED",
            "message": f"Version d'export non supportée : {payload.schema_version}",
        })
    core_content: dict[str, object] = {
        "schema_version": payload.schema_version,
        "project": payload.project,
        "conversations": payload.conversations,
        "plans": payload.plans,
        "executions": payload.executions,
    }
    if payload.checksum_sha256 is not None:
        expected_checksum = _backup_checksum(core_content)
        if not hmac.compare_digest(payload.checksum_sha256, expected_checksum):
            raise HTTPException(status_code=422, detail={
                "error_code": "E_BACKUP_CORRUPTED",
                "message": "Empreinte SHA-256 de la sauvegarde invalide ou altérée.",
            })

    raw_name = str(payload.project.get("name", "")).strip()
    if not raw_name:
        raise HTTPException(status_code=422, detail={
            "error_code": "E_PARAM_OUT_OF_RANGE",
            "message": "Nom de projet manquant dans la sauvegarde.",
        })
    units = str(payload.project.get("units", "mm")).strip()[:16] or "mm"

    validated_plans: list[tuple[str, BeamCreateContract, str]] = []
    for raw_plan in payload.plans:
        raw_beam = raw_plan.get("beam")
        if not isinstance(raw_beam, dict):
            raise HTTPException(status_code=422, detail={
                "error_code": "E_BACKUP_CORRUPTED",
                "message": "Plan invalide dans la sauvegarde.",
            })
        try:
            beam_obj = BeamCreateContract.model_validate(raw_beam)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={
                "error_code": "E_BACKUP_CORRUPTED",
                "message": f"Contrat de poutre invalide dans la sauvegarde : {exc}",
            }) from exc
        old_plan_id = str(raw_plan.get("id", f"old-{uuid.uuid4()}"))
        plan_status = str(raw_plan.get("status", "validated"))[:32]
        if plan_status == "approved":
            # Une approbation ne se transfère jamais sans nouvelle signature
            plan_status = "validated"
        validated_plans.append((old_plan_id, beam_obj, plan_status))

    new_project = Project(
        id=f"project-{uuid.uuid4()}",
        user_id=user_id,
        name=raw_name[:200],
        units=units,
    )
    db.add(new_project)
    db.flush()

    for raw_conv in payload.conversations[:100]:
        title = str(raw_conv.get("title", "Conversation importée")).strip()[:200] or "Conversation"
        raw_msgs = raw_conv.get("messages", [])
        clean_msgs: list[dict[str, str]] = []
        if isinstance(raw_msgs, list):
            for msg in raw_msgs[:200]:
                if isinstance(msg, dict) and msg.get("role") in ("user", "assistant"):
                    clean_msgs.append({
                        "role": str(msg["role"]),
                        "content": str(msg.get("content", ""))[:20_000],
                    })
        db.add(
            Conversation(
                id=f"conversation-{uuid.uuid4()}",
                project_id=new_project.id,
                user_id=user_id,
                title=title,
                messages_json=json.dumps(clean_msgs, ensure_ascii=False),
            )
        )

    plan_id_map: dict[str, str] = {}
    for old_plan_id, beam_obj, plan_status in validated_plans:
        new_plan_id = f"plan-{uuid.uuid4()}"
        plan_id_map[old_plan_id] = new_plan_id
        db.add(
            PlanRecord(
                id=new_plan_id,
                project_id=new_project.id,
                user_id=user_id,
                plan_hash=_plan_hash(beam_obj),
                plan_json=beam_obj.model_dump_json(),
                status=plan_status,
                approval_json="{}",
            )
        )
    db.flush()

    restored_executions = 0
    for raw_ex in payload.executions:
        mapped_plan_id = plan_id_map.get(str(raw_ex.get("plan_id", "")))
        if mapped_plan_id is None:
            continue
        raw_ids = raw_ex.get("cadwork_ids", [])
        clean_ids = [int(i) for i in raw_ids if isinstance(i, int)] if isinstance(raw_ids, list) else []
        db.add(
            ExecutionRecord(
                id=f"execution-{uuid.uuid4()}",
                plan_id=mapped_plan_id,
                operation_id=str(raw_ex.get("operation_id", f"{mapped_plan_id}:op:1"))[:128],
                idempotency_key=f"imported:{uuid.uuid4()}",
                status=str(raw_ex.get("status", "succeeded"))[:32],
                snapshot_hash=str(raw_ex.get("snapshot_hash", "0" * 64))[:64],
                cadwork_ids_json=json.dumps(clean_ids),
                error_code=(
                    str(raw_ex["error_code"])[:64] if raw_ex.get("error_code") is not None else None
                ),
            )
        )
        restored_executions += 1

    db.commit()
    _record_audit(
        db,
        user_id=user_id,
        action="project.imported",
        correlation_id=_correlation_id_from_request(request),
        project_id=new_project.id,
        detail={
            "source_project_id": str(payload.project.get("id", "")),
            "plans": len(validated_plans),
            "executions": restored_executions,
        },
    )
    return {
        "status": "imported",
        "project": {"id": new_project.id, "name": new_project.name, "units": new_project.units},
        "restored_conversations": min(len(payload.conversations), 100),
        "restored_plans": len(validated_plans),
        "restored_executions": restored_executions,
    }


@app.delete("/api/projects/{project_id}")
def delete_project_controlled(
    project_id: str,
    request: Request,
    confirm_delete: bool = False,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    if not confirm_delete:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_CONFIRMATION_REQUIRED",
            "message": "Confirmation explicite confirm_delete=true requise pour supprimer un projet.",
        })
    project = db.query(Project).filter(Project.id == project_id, Project.user_id == user_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Projet introuvable.",
        })
    plan_ids = [
        item.id
        for item in db.query(PlanRecord).filter(
            PlanRecord.project_id == project.id,
            PlanRecord.user_id == user_id,
        ).all()
    ]
    if plan_ids:
        db.query(ExecutionRecord).filter(ExecutionRecord.plan_id.in_(plan_ids)).delete(
            synchronize_session=False
        )
    db.query(PlanRecord).filter(
        PlanRecord.project_id == project.id,
        PlanRecord.user_id == user_id,
    ).delete(synchronize_session=False)
    db.query(Conversation).filter(
        Conversation.project_id == project.id,
        Conversation.user_id == user_id,
    ).delete(synchronize_session=False)
    db.query(AIUsage).filter(
        AIUsage.project_id == project.id,
        AIUsage.user_id == user_id,
    ).delete(synchronize_session=False)
    db.delete(project)
    db.commit()
    _record_audit(
        db,
        user_id=user_id,
        action="project.deleted",
        correlation_id=_correlation_id_from_request(request),
        project_id=project_id,
        detail={"deleted_plans": len(plan_ids)},
    )
    return {"status": "deleted", "project_id": project_id}


@app.delete("/api/auth/account")
def delete_user_account_rgpd(
    confirm_delete: bool = False,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    if not confirm_delete:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_CONFIRMATION_REQUIRED",
            "message": "Confirmation explicite confirm_delete=true requise pour supprimer le compte.",
        })
    account = db.query(UserAccount).filter(UserAccount.id == user_id).first()
    if account is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Compte utilisateur introuvable.",
        })
    plan_ids = [
        item.id
        for item in db.query(PlanRecord).filter(PlanRecord.user_id == user_id).all()
    ]
    if plan_ids:
        db.query(ExecutionRecord).filter(ExecutionRecord.plan_id.in_(plan_ids)).delete(
            synchronize_session=False
        )
    db.query(PlanRecord).filter(PlanRecord.user_id == user_id).delete(synchronize_session=False)
    db.query(Conversation).filter(Conversation.user_id == user_id).delete(synchronize_session=False)
    db.query(Project).filter(Project.user_id == user_id).delete(synchronize_session=False)
    db.query(AIUsage).filter(AIUsage.user_id == user_id).delete(synchronize_session=False)
    device_hashes = {
        dev.token_hash
        for dev in db.query(LinkDevice).filter(LinkDevice.user_id == user_id).all()
    }
    for raw_tok in list(LINK_TOKENS.keys()):
        if hash_token(raw_tok) in device_hashes:
            LINK_TOKENS.pop(raw_tok, None)
    db.query(LinkDevice).filter(LinkDevice.user_id == user_id).delete(synchronize_session=False)
    db.query(UserSession).filter(UserSession.user_id == user_id).delete(synchronize_session=False)
    db.query(AuditLog).filter(AuditLog.user_id == user_id).delete(synchronize_session=False)
    db.delete(account)
    db.commit()
    return {"status": "account_deleted", "user_id": user_id}


@app.post("/api/retention/purge")
def purge_expired_retention_data(
    request: Request,
    retention_days: Optional[int] = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    days = retention_days if retention_days is not None else _env_int("CADIA_RETENTION_DAYS", 365)
    if days < 1:
        raise HTTPException(status_code=422, detail={
            "error_code": "E_PARAM_OUT_OF_RANGE",
            "message": "retention_days doit être supérieur ou égal à 1.",
        })
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    purged_conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id, Conversation.created_at < cutoff)
        .delete(synchronize_session=False)
    )
    purged_audits = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == user_id, AuditLog.created_at < cutoff)
        .delete(synchronize_session=False)
    )
    db.commit()
    _record_audit(
        db,
        user_id=user_id,
        action="retention.purged",
        correlation_id=_correlation_id_from_request(request),
        detail={
            "retention_days": days,
            "purged_conversations": int(purged_conversations),
            "purged_audits": int(purged_audits),
        },
    )
    return {
        "status": "purged",
        "retention_days": days,
        "purged_conversations": int(purged_conversations),
        "purged_audits": int(purged_audits),
    }


@app.get("/api/diagnostics/export")
def export_diagnostic_report(
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    limits = _quota_limits_for_user(db, user_id)
    totals = _usage_totals(db, user_id, None, month_start)
    devices = (
        db.query(LinkDevice)
        .filter(LinkDevice.user_id == user_id)
        .order_by(LinkDevice.created_at.desc())
        .limit(20)
        .all()
    )
    recent_audits = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == user_id)
        .order_by(AuditLog.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "schema_version": "4.0.0",
        "generated_at": now.isoformat(),
        "correlation_id": _correlation_id_from_request(request),
        "versions": {
            "api_version": "2.0.0",
            "protocol_version": "3.0.0",
            "phase": "4",
            "provider_mode": provider_name,
        },
        "user": {
            "user_id": user_id,
            "auth_required": is_auth_required(),
            "privacy_no_pii_mode": _should_scrub_pii(db, user_id),
        },
        "bridge_status": _read_bridge_status(),
        "devices": [_serialize_link_device(dev) for dev in devices],
        "quota_summary": {
            "requests_used": totals["requests"],
            "requests_limit": int(limits["requests"]),
            "tokens_used": totals["input_tokens"] + totals["output_tokens"],
            "tokens_limit": int(limits["tokens"]),
            "estimated_cost_usd": round(float(totals["cost"]), 8),
            "budget_limit_usd": float(limits["budget"]),
        },
        "recent_audit_logs": [
            {
                "id": item.id,
                "action": item.action,
                "project_id": item.project_id,
                "correlation_id": item.correlation_id,
                "detail": json.loads(item.detail_json),
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in recent_audits
        ],
    }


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


def _snapshot_hash(beam: BeamCreateContract) -> str:
    canonical = json.dumps(
        beam.model_dump(mode="json"),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _approval_signature(plan_id: str, plan_hash: str) -> str:
    secret = os.environ.get("CADIA_LOCAL_APPROVAL_SECRET", "cadia-local-simulation-only")
    payload = f"{plan_id}:{plan_hash}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def _approval_expiry_minutes() -> int:
    value = os.environ.get("CADIA_APPROVAL_MINUTES", "15")
    try:
        minutes = int(value)
    except ValueError as exc:
        raise RuntimeError("CADIA_APPROVAL_MINUTES doit être un entier.") from exc
    if minutes < 1:
        raise RuntimeError("CADIA_APPROVAL_MINUTES doit être supérieur à zéro.")
    return minutes


@app.get("/api/cadwork/snapshot")
def get_cadwork_snapshot(user_id: str = Depends(get_current_user_id)):
    snapshot = _plugin_runtime.compute_model_snapshot(fake_cw)
    return {
        "status": "ok",
        "user_id": user_id,
        "execution_mode": "SIMULATION",
        **snapshot,
    }


@app.get("/api/cadwork/bridge/status")
def get_cadwork_bridge_status():
    return _read_bridge_status()


@app.get("/api/cadwork/bridge/snapshot")
def get_cadwork_bridge_snapshot(user_id: str = Depends(get_current_user_id)):
    response = _send_live_bridge_command(
        {"protocol_version": "3.0.0", "action": "read_snapshot"},
        timeout_seconds=3.0,
    )
    if response.get("status") != "ok":
        raise HTTPException(status_code=503, detail={
            "error_code": str(response.get("error_code", "E_CADWORK_NOT_CONNECTED")),
            "message": str(response.get("message", "Impossible de lire l'empreinte Cadwork.")),
            "execution_mode": str(response.get("execution_mode", "CADWORK")),
        })
    return {"user_id": user_id, **response}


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
    base_snap: Optional[str] = payload.base_snapshot_hash
    if base_snap is None and payload.capture_snapshot:
        base_snap = str(_plugin_runtime.compute_model_snapshot(fake_cw)["snapshot_hash"])
    if base_snap is not None:
        PLAN_BASE_SNAPSHOTS[plan_id] = base_snap
    if payload.expected_document:
        PLAN_EXPECTED_DOCUMENTS[plan_id] = payload.expected_document.strip()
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
        base_snapshot_hash=base_snap,
        expected_document=PLAN_EXPECTED_DOCUMENTS.get(plan_id),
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
    if record.status == "approved":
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
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    record = db.query(PlanRecord).filter(PlanRecord.id == plan_id, PlanRecord.user_id == user_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Plan introuvable.")
    if not approval.approved_by.strip():
        raise HTTPException(status_code=422, detail="Le signataire local est requis.")
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=_approval_expiry_minutes())
    record.status = "approved"
    record.approval_json = json.dumps({
        "approved_by": approval.approved_by.strip(),
        "approved_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
        "signature": _approval_signature(record.id, record.plan_hash),
        "requested_signature": approval.signature,
    }, ensure_ascii=False)
    record.updated_at = datetime.now(timezone.utc)
    db.commit()
    _record_audit(
        db,
        user_id=user_id,
        action="plan.approved",
        correlation_id=_correlation_id_from_request(request),
        project_id=record.project_id,
        detail={
            "plan_id": record.id,
            "plan_hash": record.plan_hash,
            "approved_by": approval.approved_by.strip(),
            "expires_at": expires_at.isoformat(),
        },
    )
    beam = BeamCreateContract.model_validate_json(record.plan_json)
    return PlanResponse(
        id=record.id,
        project_id=record.project_id,
        plan_hash=record.plan_hash,
        plan_status="approved",
        beam=beam,
    )


@app.post("/api/plans/{plan_id}/execute")
def execute_approved_plan(
    plan_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    record = db.query(PlanRecord).filter(
        PlanRecord.id == plan_id,
        PlanRecord.user_id == user_id,
    ).first()
    if record is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Plan introuvable.",
        })
    beam = BeamCreateContract.model_validate_json(record.plan_json)
    current_hash = _plan_hash(beam)
    if not hmac.compare_digest(record.plan_hash, current_hash):
        raise HTTPException(status_code=409, detail={
            "error_code": "E_PLAN_HASH_MISMATCH",
            "message": "Le plan a été modifié depuis l'approbation.",
            "execution_mode": "SIMULATION",
        })
    if record.status == "executed":
        raise HTTPException(status_code=409, detail={
            "error_code": "E_PLAN_REPLAYED",
            "message": "Ce plan a déjà été exécuté.",
            "execution_mode": "SIMULATION",
        })
    if record.status != "approved":
        raise HTTPException(status_code=409, detail={
            "error_code": "E_APPROVAL_INVALID",
            "message": "Le plan doit être approuvé avant exécution.",
            "execution_mode": "SIMULATION",
        })

    approval = json.loads(record.approval_json)
    expected_signature = _approval_signature(record.id, record.plan_hash)
    if not hmac.compare_digest(str(approval.get("signature", "")), expected_signature):
        raise HTTPException(status_code=409, detail={
            "error_code": "E_APPROVAL_INVALID",
            "message": "La signature locale du plan est invalide.",
            "execution_mode": "SIMULATION",
        })

    try:
        expires_at = datetime.fromisoformat(str(approval["expires_at"]))
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_APPROVAL_INVALID",
            "message": "La date d'expiration de l'approbation est invalide.",
            "execution_mode": "SIMULATION",
        }) from exc
    if datetime.now(timezone.utc) >= expires_at:
        record.status = "expired"
        db.commit()
        raise HTTPException(status_code=410, detail={
            "error_code": "E_APPROVAL_EXPIRED",
            "message": "L'approbation du plan a expiré.",
            "execution_mode": "SIMULATION",
        })

    validation = engine.validate_beam(beam)
    if validation["status"] != "success":
        raise HTTPException(status_code=400, detail={
            "error_code": "E_VALIDATION_FAILED",
            "message": validation["message"],
            "execution_mode": "SIMULATION",
        })
    element_id = fake_cw.execute_plan(validation)
    guid = fake_cw.get_element_cadwork_guid(element_id)
    engine.record_executed_beam(beam)
    record.status = "executed"
    record.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "status": "executed",
        "execution_mode": "SIMULATION",
        "plan_id": record.id,
        "plan_hash": record.plan_hash,
        "element_id": element_id,
        "cadwork_guid": guid,
    }


@app.post("/api/plans/{plan_id}/batch")
def start_execution_batch(
    plan_id: str,
    options: Optional[BatchExecutionRequest] = Body(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    opts = options or BatchExecutionRequest()
    if not opts.cadwork_connected:
        raise HTTPException(status_code=503, detail={
            "error_code": "E_CADWORK_NOT_CONNECTED",
            "message": "Cadwork est fermé ou non connecté ; exécution refusée avant toute modification.",
            "execution_mode": "SIMULATION",
        })
    if (
        opts.expected_document is not None
        and opts.active_document is not None
        and opts.expected_document != opts.active_document
    ):
        raise HTTPException(status_code=409, detail={
            "error_code": "E_DOCUMENT_MISMATCH",
            "message": (
                f"Document Cadwork actif ({opts.active_document}) différent du document attendu "
                f"({opts.expected_document})."
            ),
            "execution_mode": "SIMULATION",
        })

    record = db.query(PlanRecord).filter(
        PlanRecord.id == plan_id,
        PlanRecord.user_id == user_id,
    ).first()
    if record is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Plan introuvable.",
        })

    project_locked = (
        db.query(ExecutionRecord)
        .join(PlanRecord, PlanRecord.id == ExecutionRecord.plan_id)
        .filter(
            PlanRecord.project_id == record.project_id,
            ExecutionRecord.status == "executing",
        )
        .first()
    )
    if project_locked is not None:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_EXECUTION_LOCKED",
            "message": "Un lot est déjà en cours d'exécution pour ce projet.",
            "execution_mode": "SIMULATION",
        })

    existing = db.query(ExecutionRecord).filter(
        ExecutionRecord.plan_id == plan_id,
        ExecutionRecord.status.in_(("executing", "succeeded", "result_unknown")),
    ).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_PLAN_REPLAYED",
            "message": "Ce plan possède déjà une opération idempotente.",
            "execution_mode": "SIMULATION",
        })

    beam = BeamCreateContract.model_validate_json(record.plan_json)
    current_hash = _plan_hash(beam)
    if not hmac.compare_digest(record.plan_hash, current_hash):
        raise HTTPException(status_code=409, detail={
            "error_code": "E_PLAN_HASH_MISMATCH",
            "message": "Le plan a été modifié depuis l'approbation.",
            "execution_mode": "SIMULATION",
        })

    if record.status != "approved":
        raise HTTPException(status_code=409, detail={
            "error_code": "E_APPROVAL_INVALID",
            "message": "Le lot nécessite un plan approuvé.",
            "execution_mode": "SIMULATION",
        })

    approval = json.loads(record.approval_json)
    expected_signature = _approval_signature(record.id, record.plan_hash)
    if not hmac.compare_digest(str(approval.get("signature", "")), expected_signature):
        raise HTTPException(status_code=409, detail={
            "error_code": "E_APPROVAL_INVALID",
            "message": "Signature du plan invalide.",
            "execution_mode": "SIMULATION",
        })

    if "expires_at" in approval:
        try:
            expires_at = datetime.fromisoformat(str(approval["expires_at"]))
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=409, detail={
                "error_code": "E_APPROVAL_INVALID",
                "message": "La date d'expiration de l'approbation est invalide.",
                "execution_mode": "SIMULATION",
            }) from exc
        if datetime.now(timezone.utc) >= expires_at:
            record.status = "expired"
            db.commit()
            raise HTTPException(status_code=410, detail={
                "error_code": "E_APPROVAL_EXPIRED",
                "message": "L'approbation du plan a expiré.",
                "execution_mode": "SIMULATION",
            })

    expected_snap = opts.expected_snapshot_hash or PLAN_BASE_SNAPSHOTS.get(plan_id)
    live_snap = str(_plugin_runtime.compute_model_snapshot(fake_cw)["snapshot_hash"])
    if expected_snap is not None and live_snap != expected_snap:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_MODEL_CHANGED",
            "message": "Le modèle a été modifié depuis la planification ; exécution suspendue.",
            "expected_snapshot_hash": expected_snap,
            "actual_snapshot_hash": live_snap,
            "execution_mode": "SIMULATION",
        })

    operation_id = f"{plan_id}:op:1"
    idempotency_key = f"{plan_id}:op:1"
    execution = ExecutionRecord(
        id=f"execution-{uuid.uuid4()}",
        plan_id=plan_id,
        operation_id=operation_id,
        idempotency_key=idempotency_key,
        status="executing",
        snapshot_hash=live_snap.removeprefix("sha256:")[:64],
        cadwork_ids_json="[]",
    )
    db.add(execution)
    db.commit()

    validation = engine.validate_beam(beam)
    if validation["status"] != "success":
        execution.status = "failed"
        execution.error_code = "E_VALIDATION_FAILED"
        execution.error_detail = validation["message"]
        db.commit()
        return {
            "status": "failed",
            "execution_mode": "SIMULATION",
            "execution_id": execution.id,
            "operation_id": operation_id,
            "error_code": execution.error_code,
            "message": execution.error_detail,
        }

    marker = f"cadia:{idempotency_key}"
    plugin_cmd = {
        "protocol_version": "3.0.0",
        "action": "execute_plan",
        "idempotency_key": idempotency_key,
        "marker": marker,
        "marker_attribute": opts.marker_attribute,
        "expected_plan_hash": record.plan_hash,
        "plan": {
            "plan_id": plan_id,
            "plan_hash": record.plan_hash,
            "status": "approved",
            "approval": approval,
        },
        "creation_result": validation,
    }
    plugin_resp = json.loads(
        _plugin_runtime.process_command(json.dumps(plugin_cmd, ensure_ascii=False), adapter=fake_cw)
    )
    if plugin_resp.get("status") != "success":
        execution.status = (
            "result_unknown" if plugin_resp.get("status") == "result_unknown" else "failed"
        )
        execution.error_code = str(plugin_resp.get("error_code", "E_CADWORK_API_ERROR"))
        execution.error_detail = str(plugin_resp.get("message", "Échec Plugin"))
        execution.cadwork_ids_json = json.dumps(plugin_resp.get("cadwork_ids", []))
        db.commit()
        return {
            "status": execution.status,
            "execution_mode": "SIMULATION",
            "execution_id": execution.id,
            "operation_id": operation_id,
            "error_code": execution.error_code,
            "message": execution.error_detail,
        }

    created_ids = list(plugin_resp["cadwork_ids"])
    execution.status = "succeeded"
    execution.cadwork_ids_json = json.dumps(created_ids)
    engine.record_executed_beam(beam)
    record.status = "executed"
    db.commit()
    return {
        "status": "succeeded",
        "execution_mode": "SIMULATION",
        "execution_id": execution.id,
        "operation_id": operation_id,
        "cadwork_ids": created_ids,
        "marker": marker,
        "post_snapshot_hash": plugin_resp.get("post_snapshot_hash"),
    }


def _record_beam_once(beam: BeamCreateContract) -> None:
    box = engine.compute_beam_box(beam)
    if not any(existing.coincides(box) for existing in engine.existing_boxes):
        engine.existing_boxes.append(box)


def _remove_beam_box(beam: BeamCreateContract) -> None:
    target = engine.compute_beam_box(beam)
    engine.existing_boxes = [
        existing for existing in engine.existing_boxes if not existing.coincides(target)
    ]


@app.post("/api/executions/{execution_id}/reconcile")
def reconcile_execution(
    execution_id: str,
    options: Optional[ReconcileRequest] = Body(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    opts = options or ReconcileRequest()
    execution = db.query(ExecutionRecord).filter(ExecutionRecord.id == execution_id).first()
    if execution is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Exécution introuvable.",
        })
    plan = db.query(PlanRecord).filter(
        PlanRecord.id == execution.plan_id,
        PlanRecord.user_id == user_id,
    ).first()
    if plan is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Plan d'exécution introuvable.",
        })
    beam = BeamCreateContract.model_validate_json(plan.plan_json)
    if execution.status == "succeeded":
        ids = json.loads(execution.cadwork_ids_json)
        if not ids:
            execution.status = "failed"
            execution.error_code = "E_ELEMENT_NOT_FOUND"
            execution.error_detail = "Aucun identifiant simulé trouvé lors de la relecture."
        db.commit()
    elif execution.status == "failed":
        execution.status = "failed"
    else:
        marker = f"cadia:{execution.idempotency_key}"
        reconcile_cmd = {
            "protocol_version": "3.0.0",
            "action": "reconcile_plan",
            "marker": marker,
            "marker_attribute": opts.marker_attribute,
            "expected_parameters": beam.model_dump(mode="json"),
        }
        plugin_resp = json.loads(
            _plugin_runtime.process_command(
                json.dumps(reconcile_cmd, ensure_ascii=False),
                adapter=fake_cw,
            )
        )
        if plugin_resp.get("status") == "succeeded":
            found_ids = list(plugin_resp.get("cadwork_ids", []))
            execution.status = "succeeded"
            execution.cadwork_ids_json = json.dumps(found_ids)
            execution.error_code = None
            execution.error_detail = None
            plan.status = "executed"
            _record_beam_once(beam)
            db.commit()
        elif plugin_resp.get("status") == "failed" and opts.confirm_readback:
            execution.status = "failed"
            execution.error_code = "E_ELEMENT_NOT_FOUND"
            execution.error_detail = "Aucun élément marqué retrouvé lors de la relecture confirmée."
            db.commit()
        else:
            execution.status = "result_unknown"
            execution.error_code = "E_RESULT_UNKNOWN"
            execution.error_detail = str(
                plugin_resp.get(
                    "message",
                    "Confirmation par relecture indisponible dans ce protocole local.",
                )
            )
            db.commit()
    return {
        "execution_id": execution.id,
        "status": execution.status,
        "execution_mode": "SIMULATION",
        "cadwork_ids": json.loads(execution.cadwork_ids_json),
        "error_code": execution.error_code,
        "message": execution.error_detail,
    }


@app.post("/api/plans/{plan_id}/rollback")
def rollback_executed_plan(
    plan_id: str,
    payload: RollbackRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    if not payload.confirm_delete:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_APPROVAL_INVALID",
            "message": "Confirmation explicite confirm_delete=true requise pour annuler le plan.",
            "execution_mode": "SIMULATION",
        })
    record = db.query(PlanRecord).filter(
        PlanRecord.id == plan_id,
        PlanRecord.user_id == user_id,
    ).first()
    if record is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Plan introuvable.",
        })
    execution = db.query(ExecutionRecord).filter(
        ExecutionRecord.plan_id == plan_id,
        ExecutionRecord.status.in_(("succeeded", "result_unknown")),
    ).first()
    if execution is None:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Aucune exécution associée à annuler pour ce plan.",
            "execution_mode": "SIMULATION",
        })

    beam = BeamCreateContract.model_validate_json(record.plan_json)
    marker = f"cadia:{execution.idempotency_key}"
    rollback_cmd = {
        "protocol_version": "3.0.0",
        "action": "rollback_plan",
        "confirm_delete": True,
        "force_modified": payload.force_modified,
        "marker": marker,
        "marker_attribute": payload.marker_attribute,
        "expected_parameters": beam.model_dump(mode="json"),
    }
    plugin_resp = json.loads(
        _plugin_runtime.process_command(json.dumps(rollback_cmd, ensure_ascii=False), adapter=fake_cw)
    )
    if plugin_resp.get("status") != "rolled_back":
        err_code = str(plugin_resp.get("error_code", "E_CADWORK_API_ERROR"))
        detail_payload: dict[str, object] = {
            "error_code": err_code,
            "message": str(plugin_resp.get("message", "Échec de l'annulation du plan.")),
            "execution_mode": "SIMULATION",
        }
        if "modified_element_ids" in plugin_resp:
            detail_payload["modified_element_ids"] = plugin_resp["modified_element_ids"]
        raise HTTPException(status_code=409, detail=detail_payload)

    _remove_beam_box(beam)
    execution.status = "rolled_back"
    record.status = "rolled_back"
    record.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "status": "rolled_back",
        "execution_mode": "SIMULATION",
        "plan_id": plan_id,
        "deleted_ids": plugin_resp["deleted_ids"],
        "post_snapshot_hash": plugin_resp.get("post_snapshot_hash"),
    }


@app.post("/api/plans/{plan_id}/execute-cadwork")
def execute_plan_on_live_cadwork(
    plan_id: str,
    options: Optional[CadworkBridgeExecuteRequest] = Body(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    opts = options or CadworkBridgeExecuteRequest()
    bridge_state = _read_bridge_status()
    if not bridge_state["connected"]:
        raise HTTPException(status_code=503, detail={
            "error_code": "E_CADWORK_NOT_CONNECTED",
            "message": "Pont Cadwork hors ligne : ouvrez P3-06 dans CADIA_LAUNCHER avant d'exécuter.",
            "execution_mode": "SIMULATION",
        })

    record = db.query(PlanRecord).filter(
        PlanRecord.id == plan_id,
        PlanRecord.user_id == user_id,
    ).first()
    if record is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Plan introuvable.",
        })

    project_locked = (
        db.query(ExecutionRecord)
        .join(PlanRecord, PlanRecord.id == ExecutionRecord.plan_id)
        .filter(
            PlanRecord.project_id == record.project_id,
            ExecutionRecord.status == "executing",
        )
        .first()
    )
    if project_locked is not None:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_EXECUTION_LOCKED",
            "message": "Un plan est déjà en cours d'exécution pour ce projet.",
            "execution_mode": "CADWORK",
        })

    existing = db.query(ExecutionRecord).filter(
        ExecutionRecord.plan_id == plan_id,
        ExecutionRecord.status.in_(("executing", "succeeded", "result_unknown")),
    ).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_PLAN_REPLAYED",
            "message": "Ce plan a déjà été envoyé ou exécuté.",
            "execution_mode": "CADWORK",
        })

    beam = BeamCreateContract.model_validate_json(record.plan_json)
    if not hmac.compare_digest(record.plan_hash, _plan_hash(beam)):
        raise HTTPException(status_code=409, detail={
            "error_code": "E_PLAN_HASH_MISMATCH",
            "message": "Le plan a été modifié depuis l'approbation.",
            "execution_mode": "CADWORK",
        })
    if record.status != "approved":
        raise HTTPException(status_code=409, detail={
            "error_code": "E_APPROVAL_INVALID",
            "message": "Le plan doit être approuvé avant envoi à Cadwork.",
            "execution_mode": "CADWORK",
        })

    approval = json.loads(record.approval_json)
    expected_signature = _approval_signature(record.id, record.plan_hash)
    if not hmac.compare_digest(str(approval.get("signature", "")), expected_signature):
        raise HTTPException(status_code=409, detail={
            "error_code": "E_APPROVAL_INVALID",
            "message": "Signature d'approbation invalide.",
            "execution_mode": "CADWORK",
        })
    if "expires_at" in approval:
        try:
            expires_at = datetime.fromisoformat(str(approval["expires_at"]))
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=409, detail={
                "error_code": "E_APPROVAL_INVALID",
                "message": "Date d'expiration d'approbation invalide.",
                "execution_mode": "CADWORK",
            }) from exc
        if datetime.now(timezone.utc) >= expires_at:
            record.status = "expired"
            db.commit()
            raise HTTPException(status_code=410, detail={
                "error_code": "E_APPROVAL_EXPIRED",
                "message": "L'approbation du plan a expiré.",
                "execution_mode": "CADWORK",
            })

    validation = engine.validate_beam(beam)
    if validation["status"] != "success":
        raise HTTPException(status_code=400, detail={
            "error_code": "E_VALIDATION_FAILED",
            "message": validation["message"],
            "execution_mode": "CADWORK",
        })

    operation_id = f"{plan_id}:op:1"
    idempotency_key = f"{plan_id}:op:1"
    marker = f"cadia:{idempotency_key}"
    expected_snap = opts.expected_snapshot_hash or PLAN_BASE_SNAPSHOTS.get(plan_id)

    execution = ExecutionRecord(
        id=f"execution-{uuid.uuid4()}",
        plan_id=plan_id,
        operation_id=operation_id,
        idempotency_key=idempotency_key,
        status="executing",
        snapshot_hash=(expected_snap or _snapshot_hash(beam)).removeprefix("sha256:")[:64],
        cadwork_ids_json="[]",
    )
    db.add(execution)
    db.commit()

    plugin_cmd: dict[str, object] = {
        "protocol_version": "3.0.0",
        "action": "execute_plan",
        "idempotency_key": idempotency_key,
        "marker": marker,
        "marker_attribute": opts.marker_attribute,
        "expected_plan_hash": record.plan_hash,
        "plan": {
            "plan_id": plan_id,
            "plan_hash": record.plan_hash,
            "status": "approved",
            "approval": approval,
        },
        "creation_result": validation,
    }
    if expected_snap is not None:
        plugin_cmd["expected_snapshot_hash"] = expected_snap
    expected_doc = opts.expected_document or PLAN_EXPECTED_DOCUMENTS.get(plan_id)
    if expected_doc is not None:
        plugin_cmd["expected_document"] = expected_doc

    response = _send_live_bridge_command(plugin_cmd, timeout_seconds=opts.timeout_seconds)
    resp_status = str(response.get("status", "error"))
    if resp_status != "success":
        err_code = str(response.get("error_code", "E_CADWORK_API_ERROR"))
        err_msg = str(response.get("message", "Échec d'exécution Cadwork."))
        if resp_status == "result_unknown":
            execution.status = "result_unknown"
            execution.error_code = err_code
            execution.error_detail = err_msg
            db.commit()
            return {
                "status": "result_unknown",
                "execution_mode": "CADWORK",
                "execution_id": execution.id,
                "operation_id": operation_id,
                "marker": marker,
                "error_code": err_code,
                "message": err_msg,
            }
        execution.status = "failed"
        execution.error_code = err_code
        execution.error_detail = err_msg
        db.commit()
        raise HTTPException(status_code=409, detail={
            "error_code": err_code,
            "message": err_msg,
            "execution_mode": "CADWORK",
        })

    raw_ids = response.get("cadwork_ids")
    created_ids = [int(item) for item in raw_ids] if isinstance(raw_ids, list) else []
    execution.status = "succeeded"
    execution.cadwork_ids_json = json.dumps(created_ids)
    record.status = "executed"
    record.updated_at = datetime.now(timezone.utc)
    _record_beam_once(beam)
    db.commit()
    return {
        "status": "succeeded",
        "execution_mode": "CADWORK",
        "execution_id": execution.id,
        "operation_id": operation_id,
        "cadwork_ids": created_ids,
        "cadwork_guid": response.get("cadwork_guid"),
        "marker": marker,
        "post_snapshot_hash": response.get("post_snapshot_hash"),
    }


@app.post("/api/executions/{execution_id}/reconcile-cadwork")
def reconcile_execution_on_live_cadwork(
    execution_id: str,
    options: Optional[ReconcileRequest] = Body(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    opts = options or ReconcileRequest(confirm_readback=True)
    execution = db.query(ExecutionRecord).filter(ExecutionRecord.id == execution_id).first()
    if execution is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Exécution introuvable.",
        })
    plan = db.query(PlanRecord).filter(
        PlanRecord.id == execution.plan_id,
        PlanRecord.user_id == user_id,
    ).first()
    if plan is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Plan d'exécution introuvable.",
        })
    beam = BeamCreateContract.model_validate_json(plan.plan_json)
    marker = f"cadia:{execution.idempotency_key}"
    response = _send_live_bridge_command(
        {
            "protocol_version": "3.0.0",
            "action": "reconcile_plan",
            "marker": marker,
            "marker_attribute": opts.marker_attribute,
            "expected_parameters": beam.model_dump(mode="json"),
        },
        timeout_seconds=4.0,
    )
    if response.get("status") == "succeeded":
        raw_ids = response.get("cadwork_ids")
        found_ids = [int(item) for item in raw_ids] if isinstance(raw_ids, list) else []
        execution.status = "succeeded"
        execution.cadwork_ids_json = json.dumps(found_ids)
        execution.error_code = None
        execution.error_detail = None
        plan.status = "executed"
        _record_beam_once(beam)
        db.commit()
    elif response.get("status") == "failed":
        execution.status = "failed"
        execution.error_code = "E_ELEMENT_NOT_FOUND"
        execution.error_detail = str(response.get("message", "Élément marqué absent dans Cadwork."))
        db.commit()
    else:
        execution.status = "result_unknown"
        execution.error_code = str(response.get("error_code", "E_RESULT_UNKNOWN"))
        execution.error_detail = str(response.get("message", "État Cadwork encore incertain."))
        db.commit()
    return {
        "execution_id": execution.id,
        "status": execution.status,
        "execution_mode": "CADWORK",
        "cadwork_ids": json.loads(execution.cadwork_ids_json),
        "error_code": execution.error_code,
        "message": execution.error_detail,
    }


@app.post("/api/plans/{plan_id}/rollback-cadwork")
def rollback_plan_on_live_cadwork(
    plan_id: str,
    payload: RollbackRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    if not payload.confirm_delete:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_APPROVAL_INVALID",
            "message": "Confirmation explicite confirm_delete=true requise avant suppression dans Cadwork.",
            "execution_mode": "CADWORK",
        })
    record = db.query(PlanRecord).filter(
        PlanRecord.id == plan_id,
        PlanRecord.user_id == user_id,
    ).first()
    if record is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Plan introuvable.",
        })
    execution = db.query(ExecutionRecord).filter(
        ExecutionRecord.plan_id == plan_id,
        ExecutionRecord.status.in_(("succeeded", "result_unknown")),
    ).first()
    if execution is None:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Aucune exécution Cadwork à annuler pour ce plan.",
            "execution_mode": "CADWORK",
        })

    beam = BeamCreateContract.model_validate_json(record.plan_json)
    marker = f"cadia:{execution.idempotency_key}"
    response = _send_live_bridge_command(
        {
            "protocol_version": "3.0.0",
            "action": "rollback_plan",
            "confirm_delete": True,
            "force_modified": payload.force_modified,
            "marker": marker,
            "marker_attribute": payload.marker_attribute,
            "expected_parameters": beam.model_dump(mode="json"),
        },
        timeout_seconds=5.0,
    )
    if response.get("status") != "rolled_back":
        err_code = str(response.get("error_code", "E_CADWORK_API_ERROR"))
        detail_payload: dict[str, object] = {
            "error_code": err_code,
            "message": str(response.get("message", "Échec de l'annulation dans Cadwork.")),
            "execution_mode": "CADWORK",
        }
        if "modified_element_ids" in response:
            detail_payload["modified_element_ids"] = response["modified_element_ids"]
        raise HTTPException(status_code=409, detail=detail_payload)

    _remove_beam_box(beam)
    execution.status = "rolled_back"
    record.status = "rolled_back"
    record.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "status": "rolled_back",
        "execution_mode": "CADWORK",
        "plan_id": plan_id,
        "deleted_ids": response.get("deleted_ids", []),
        "post_snapshot_hash": response.get("post_snapshot_hash"),
    }


@app.post("/api/batches/{batch_id}/stop")
def request_batch_stop(batch_id: str, user_id: str = Depends(get_current_user_id)):
    BATCH_STOP_REQUESTS.add(batch_id)
    return {
        "status": "stop_requested",
        "batch_id": batch_id,
        "user_id": user_id,
        "execution_mode": "SIMULATION",
    }


@app.post("/api/batches/execute")
def execute_chunked_batch(
    payload: MultiOperationBatchRequest,
    batch_id: Optional[str] = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Execute multiple beam operations in chunks with stop-between-chunks and stop-on-first-error."""
    project = db.query(Project).filter(
        Project.id == payload.project_id,
        Project.user_id == user_id,
    ).first()
    if project is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Projet introuvable.",
        })
    if payload.chunk_size < 1 or payload.chunk_size > 100:
        raise HTTPException(status_code=422, detail={
            "error_code": "E_PARAM_OUT_OF_RANGE",
            "message": "chunk_size doit être compris entre 1 et 100.",
        })
    if not payload.operations or len(payload.operations) > 500:
        raise HTTPException(status_code=422, detail={
            "error_code": "E_PARAM_OUT_OF_RANGE",
            "message": "Le nombre d'opérations d'un lot doit être compris entre 1 et 500.",
        })

    active_batch_id = batch_id or f"batch-{uuid.uuid4()}"
    completed: list[dict[str, object]] = []
    skipped: list[dict[str, object]] = []
    failed: dict[str, object] | None = None
    stopped_between_chunks = False

    total = len(payload.operations)
    for chunk_index, start in enumerate(range(0, total, payload.chunk_size), start=1):
        if active_batch_id in BATCH_STOP_REQUESTS or (
            payload.stop_after_chunk is not None and chunk_index > payload.stop_after_chunk
        ):
            stopped_between_chunks = True
            for rem_idx in range(start, total):
                skipped.append({
                    "operation_index": rem_idx + 1,
                    "status": "skipped",
                    "reason": "stopped_between_chunks",
                })
            break

        chunk = payload.operations[start : start + payload.chunk_size]
        for offset_in_chunk, raw_op in enumerate(chunk):
            op_index = start + offset_in_chunk + 1
            op_id = f"{active_batch_id}:op:{op_index}"
            marker = f"cadia:{op_id}"
            try:
                beam = BeamCreateContract.model_validate(raw_op)
            except ValueError as exc:
                failed = {
                    "operation_index": op_index,
                    "operation_id": op_id,
                    "status": "failed",
                    "error_code": "E_VALIDATION_FAILED",
                    "message": str(exc),
                }
            else:
                validation = engine.validate_beam(beam)
                if validation["status"] != "success":
                    failed = {
                        "operation_index": op_index,
                        "operation_id": op_id,
                        "status": "failed",
                        "error_code": "E_VALIDATION_FAILED",
                        "message": validation["message"],
                    }
                else:
                    cmd = {
                        "protocol_version": "3.0.0",
                        "action": "execute_plan",
                        "idempotency_key": op_id,
                        "marker": marker,
                        "marker_attribute": payload.marker_attribute,
                        "plan": {
                            "plan_id": active_batch_id,
                            "status": "approved",
                            "approval": {"signature": "BATCH_APPROVED"},
                        },
                        "creation_result": validation,
                    }
                    resp = json.loads(
                        _plugin_runtime.process_command(
                            json.dumps(cmd, ensure_ascii=False),
                            adapter=fake_cw,
                        )
                    )
                    if resp.get("status") != "success":
                        failed = {
                            "operation_index": op_index,
                            "operation_id": op_id,
                            "status": "failed",
                            "error_code": str(resp.get("error_code", "E_CADWORK_API_ERROR")),
                            "message": str(resp.get("message", "Échec opération")),
                        }
                    else:
                        _record_beam_once(beam)
                        completed.append({
                            "operation_index": op_index,
                            "operation_id": op_id,
                            "status": "succeeded",
                            "cadwork_ids": resp["cadwork_ids"],
                            "marker": marker,
                        })

            if failed is not None:
                for rem_idx in range(op_index, total):
                    skipped.append({
                        "operation_index": rem_idx + 1,
                        "status": "skipped",
                        "reason": "stopped_on_first_error",
                    })
                break
        if failed is not None:
            break

    BATCH_STOP_REQUESTS.discard(active_batch_id)
    if failed is not None:
        overall = "partially_failed" if completed else "failed"
    elif stopped_between_chunks:
        overall = "stopped"
    else:
        overall = "succeeded"

    return {
        "batch_id": active_batch_id,
        "status": overall,
        "execution_mode": "SIMULATION",
        "completed_operations": completed,
        "failed_operation": failed,
        "skipped_operations": skipped,
    }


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
    return {
        "status": "ok",
        "phase": "phase 4 - comptes et durcissement",
        "execution_mode": "SIMULATION",
    }


def _serialize_user_profile(db: Session, user_id: str) -> dict[str, object]:
    account = db.query(UserAccount).filter(UserAccount.id == user_id).first()
    limits = _quota_limits_for_user(db, user_id)
    if account is None:
        return {
            "user_id": user_id,
            "email": None,
            "display_name": user_id,
            "authenticated_account": False,
            "auth_required": is_auth_required(),
            "terms_accepted": False,
            "terms_accepted_at": None,
            "privacy_no_pii_mode": _should_scrub_pii(db, user_id),
            "quotas": {
                "monthly_request_limit": int(limits["requests"]),
                "monthly_token_limit": int(limits["tokens"]),
                "monthly_budget_usd": float(limits["budget"]),
            },
        }
    return {
        "user_id": account.id,
        "email": account.email,
        "display_name": account.display_name,
        "authenticated_account": True,
        "auth_required": is_auth_required(),
        "terms_accepted": account.terms_accepted_at is not None,
        "terms_accepted_at": (
            account.terms_accepted_at.isoformat() if account.terms_accepted_at else None
        ),
        "privacy_no_pii_mode": bool(account.privacy_no_pii_mode),
        "quotas": {
            "monthly_request_limit": int(limits["requests"]),
            "monthly_token_limit": int(limits["tokens"]),
            "monthly_budget_usd": float(limits["budget"]),
        },
    }


@app.post("/api/auth/register")
def register_user_account(
    payload: AuthRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    email = validate_email(payload.email)
    validate_password(payload.password)
    display_name = payload.display_name.strip()[:120] or "Dessinateur"
    existing = db.query(UserAccount).filter(UserAccount.email == email).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_ACCOUNT_EXISTS",
            "message": "Un compte existe déjà pour cette adresse e-mail.",
        })
    salt_hex, pwd_hash_hex = hash_password(payload.password)
    now = datetime.now(timezone.utc)
    account = UserAccount(
        id=f"user-{uuid.uuid4()}",
        email=email,
        display_name=display_name,
        password_salt=salt_hex,
        password_hash=pwd_hash_hex,
        privacy_no_pii_mode=1,
        terms_accepted_at=now if payload.accept_terms else None,
        created_at=now,
    )
    db.add(account)
    db.commit()
    access_token, expires_at = issue_session_token(db, account.id)
    _record_audit(
        db,
        user_id=account.id,
        action="auth.register",
        correlation_id=_correlation_id_from_request(request),
        detail={"email": email, "terms_accepted": payload.accept_terms},
    )
    return {
        "status": "registered",
        "access_token": access_token,
        "token_type": "bearer",
        "expires_at": expires_at.isoformat(),
        "user": _serialize_user_profile(db, account.id),
    }


@app.post("/api/auth/login")
def login_user_account(
    payload: AuthLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    email = validate_email(payload.email)
    account = db.query(UserAccount).filter(UserAccount.email == email).first()
    if account is None or not verify_password(
        payload.password,
        account.password_salt,
        account.password_hash,
    ):
        raise HTTPException(status_code=401, detail={
            "error_code": "E_AUTH_INVALID",
            "message": "Identifiants invalides.",
        })
    access_token, expires_at = issue_session_token(db, account.id)
    _record_audit(
        db,
        user_id=account.id,
        action="auth.login",
        correlation_id=_correlation_id_from_request(request),
        detail={"email": email},
    )
    return {
        "status": "authenticated",
        "access_token": access_token,
        "token_type": "bearer",
        "expires_at": expires_at.isoformat(),
        "user": _serialize_user_profile(db, account.id),
    }


@app.post("/api/auth/logout")
def logout_user_account(
    request: Request,
    authorization: Optional[str] = Header(None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    token = extract_bearer_token(authorization)
    if token:
        digest = hash_token(token)
        session = db.query(UserSession).filter(UserSession.token_hash == digest).first()
        if session is not None and session.revoked_at is None:
            session.revoked_at = datetime.now(timezone.utc)
            db.commit()
    _record_audit(
        db,
        user_id=user_id,
        action="auth.logout",
        correlation_id=_correlation_id_from_request(request),
    )
    return {"status": "logged_out", "user_id": user_id}


@app.get("/api/auth/me")
def get_current_user_profile(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return _serialize_user_profile(db, user_id)


@app.put("/api/auth/preferences")
def update_user_preferences(
    payload: AuthPreferencesRequest,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    account = db.query(UserAccount).filter(UserAccount.id == user_id).first()
    if account is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Compte utilisateur enregistré requis pour modifier les préférences persistantes.",
        })
    if payload.accept_terms is True and account.terms_accepted_at is None:
        account.terms_accepted_at = datetime.now(timezone.utc)
    if payload.privacy_no_pii_mode is not None:
        account.privacy_no_pii_mode = 1 if payload.privacy_no_pii_mode else 0
    if payload.monthly_request_limit is not None:
        if payload.monthly_request_limit < 0:
            raise HTTPException(status_code=422, detail={
                "error_code": "E_PARAM_OUT_OF_RANGE",
                "message": "monthly_request_limit doit être positif ou nul.",
            })
        account.monthly_request_limit = payload.monthly_request_limit
    if payload.monthly_token_limit is not None:
        if payload.monthly_token_limit < 0:
            raise HTTPException(status_code=422, detail={
                "error_code": "E_PARAM_OUT_OF_RANGE",
                "message": "monthly_token_limit doit être positif ou nul.",
            })
        account.monthly_token_limit = payload.monthly_token_limit
    if payload.monthly_budget_usd is not None:
        if payload.monthly_budget_usd < 0:
            raise HTTPException(status_code=422, detail={
                "error_code": "E_PARAM_OUT_OF_RANGE",
                "message": "monthly_budget_usd doit être positif ou nul.",
            })
        account.monthly_budget_usd = payload.monthly_budget_usd
    db.commit()
    _record_audit(
        db,
        user_id=user_id,
        action="auth.preferences_updated",
        correlation_id=_correlation_id_from_request(request),
        detail={
            "terms_accepted": account.terms_accepted_at is not None,
            "privacy_no_pii_mode": bool(account.privacy_no_pii_mode),
        },
    )
    return _serialize_user_profile(db, user_id)


def _resolve_active_link_device(
    db: Session,
    x_cadia_link_token: Optional[str],
) -> tuple[str, str, Optional[LinkDevice]]:
    if not x_cadia_link_token:
        raise HTTPException(status_code=401, detail={
            "error_code": "E_LINK_NOT_PAIRED",
            "message": "Jeton Link manquant ou invalide.",
        })
    digest = hash_token(x_cadia_link_token)
    device = db.query(LinkDevice).filter(LinkDevice.token_hash == digest).first()
    if device is not None:
        if device.revoked_at is not None:
            raise HTTPException(status_code=401, detail={
                "error_code": "E_LINK_REVOKED",
                "message": "Cet appareil Link a été révoqué.",
            })
        device.last_seen_at = datetime.now(timezone.utc)
        db.commit()
        return device.user_id, device.device_id, device
    if x_cadia_link_token in LINK_TOKENS:
        return "user_default", LINK_TOKENS[x_cadia_link_token], None
    raise HTTPException(status_code=401, detail={
        "error_code": "E_LINK_NOT_PAIRED",
        "message": "Jeton Link manquant ou invalide.",
    })


def _serialize_link_device(device: LinkDevice) -> dict[str, object]:
    return {
        "id": device.id,
        "user_id": device.user_id,
        "device_id": device.device_id,
        "label": device.label,
        "protocol_version": device.protocol_version,
        "link_version": device.link_version,
        "cadwork_version": device.cadwork_version,
        "embedded_python": device.embedded_python,
        "capabilities": json.loads(device.capabilities_json),
        "active": device.revoked_at is None,
        "last_seen_at": device.last_seen_at.isoformat() if device.last_seen_at else None,
        "revoked_at": device.revoked_at.isoformat() if device.revoked_at else None,
        "created_at": device.created_at.isoformat() if device.created_at else None,
    }


@app.post("/api/link/pair")
def pair_link(
    payload: LinkPairRequest,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    device_id = "".join(
        character for character in payload.device_id.strip()
        if character.isalnum() or character in "-_"
    )[:128]
    if not device_id:
        raise HTTPException(status_code=422, detail={
            "error_code": "E_LINK_NOT_PAIRED",
            "message": "Identifiant d'appareil invalide.",
        })
    label = payload.label.strip()[:120] or "Poste Windows Cadwork"
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    existing = db.query(LinkDevice).filter(
        LinkDevice.user_id == user_id,
        LinkDevice.device_id == device_id,
        LinkDevice.revoked_at.is_(None),
    ).first()
    if existing is not None:
        existing.token_hash = hash_token(token)
        existing.label = label
        existing.last_seen_at = now
        record = existing
    else:
        record = LinkDevice(
            id=f"linkdev-{uuid.uuid4()}",
            user_id=user_id,
            device_id=device_id,
            label=label,
            token_hash=hash_token(token),
            last_seen_at=now,
            created_at=now,
        )
        db.add(record)
    db.commit()
    LINK_TOKENS[token] = device_id
    _record_audit(
        db,
        user_id=user_id,
        action="device.paired",
        correlation_id=_correlation_id_from_request(request),
        detail={"device_record_id": record.id, "device_id": device_id, "label": label},
    )
    return {
        "status": "paired",
        "device_record_id": record.id,
        "device_id": device_id,
        "user_id": user_id,
        "link_token": token,
        "server_time": now.isoformat(),
        "execution_mode": "SIMULATION",
    }


@app.get("/api/link/devices")
def list_link_devices(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    devices = (
        db.query(LinkDevice)
        .filter(LinkDevice.user_id == user_id)
        .order_by(LinkDevice.created_at.desc())
        .all()
    )
    return {"devices": [_serialize_link_device(item) for item in devices]}


@app.post("/api/link/devices/{device_record_id}/rotate")
def rotate_link_device_token(
    device_record_id: str,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    device = db.query(LinkDevice).filter(
        LinkDevice.id == device_record_id,
        LinkDevice.user_id == user_id,
    ).first()
    if device is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Appareil Link introuvable.",
        })
    if device.revoked_at is not None:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_LINK_REVOKED",
            "message": "Impossible de renouveler un appareil déjà révoqué.",
        })
    old_hash = device.token_hash
    for raw_tok in list(LINK_TOKENS.keys()):
        if hash_token(raw_tok) == old_hash:
            LINK_TOKENS.pop(raw_tok, None)
    new_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    device.token_hash = hash_token(new_token)
    device.last_seen_at = now
    db.commit()
    LINK_TOKENS[new_token] = device.device_id
    _record_audit(
        db,
        user_id=user_id,
        action="device.rotated",
        correlation_id=_correlation_id_from_request(request),
        detail={"device_record_id": device.id, "device_id": device.device_id},
    )
    return {
        "status": "rotated",
        "device_record_id": device.id,
        "device_id": device.device_id,
        "link_token": new_token,
        "server_time": now.isoformat(),
    }


@app.post("/api/link/devices/{device_record_id}/revoke")
def revoke_link_device(
    device_record_id: str,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    device = db.query(LinkDevice).filter(
        LinkDevice.id == device_record_id,
        LinkDevice.user_id == user_id,
    ).first()
    if device is None:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Appareil Link introuvable.",
        })
    now = datetime.now(timezone.utc)
    target_hash = device.token_hash
    for raw_tok in list(LINK_TOKENS.keys()):
        if hash_token(raw_tok) == target_hash:
            LINK_TOKENS.pop(raw_tok, None)
    device.revoked_at = now
    db.commit()
    _record_audit(
        db,
        user_id=user_id,
        action="device.revoked",
        correlation_id=_correlation_id_from_request(request),
        detail={"device_record_id": device.id, "device_id": device.device_id},
    )
    return {
        "status": "revoked",
        "device_record_id": device.id,
        "device_id": device.device_id,
        "revoked_at": now.isoformat(),
    }


@app.post("/api/link/hello")
def link_hello(
    payload: LinkHelloRequest,
    x_cadia_link_token: str | None = Header(None),
    db: Session = Depends(get_db),
):
    owner_user_id, device_id, device = _resolve_active_link_device(db, x_cadia_link_token)
    if payload.device_id is not None and payload.device_id != device_id:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_LINK_NOT_PAIRED",
            "message": "L'appareil déclaré ne correspond pas au jeton appairé.",
        })
    if payload.protocol_version != "3.0.0":
        raise HTTPException(status_code=409, detail={
            "error_code": "E_PLUGIN_PROTOCOL_MISMATCH",
            "message": "Version du protocole Link/Plugin incompatible.",
        })
    version_clean = payload.cadwork_version.strip().lower()
    if not (version_clean.startswith("2025") or version_clean == "unknown"):
        raise HTTPException(status_code=409, detail={
            "error_code": "E_CADWORK_VERSION_UNSUPPORTED",
            "message": f"Version de Cadwork non supportée : {payload.cadwork_version}",
        })
    capabilities = sorted(set(payload.capabilities))
    now = datetime.now(timezone.utc)
    if device is not None:
        device.protocol_version = payload.protocol_version[:32]
        device.link_version = payload.link_version[:32]
        device.cadwork_version = payload.cadwork_version[:64]
        device.embedded_python = payload.embedded_python[:64]
        device.capabilities_json = json.dumps(capabilities, ensure_ascii=False)
        device.last_seen_at = now
        db.commit()
    LINK_HELLO[device_id] = {
        "user_id": owner_user_id,
        "protocol_version": payload.protocol_version,
        "link_version": payload.link_version,
        "cadwork_version": payload.cadwork_version,
        "embedded_python": payload.embedded_python,
        "capabilities": capabilities,
    }
    return {
        "status": "connected",
        "device_id": device_id,
        "user_id": owner_user_id,
        "accepted_protocol": "3.0.0",
        "accepted_capabilities": capabilities,
        "server_time": now.isoformat(),
        "execution_mode": "SIMULATION",
    }


@app.post("/api/link/heartbeat")
def link_heartbeat(
    payload: Optional[LinkHeartbeatRequest] = Body(default=None),
    x_cadia_link_token: str | None = Header(None),
    db: Session = Depends(get_db),
):
    owner_user_id, device_id, _device = _resolve_active_link_device(db, x_cadia_link_token)
    req_data = payload or LinkHeartbeatRequest()
    if req_data.device_id is not None and req_data.device_id != device_id:
        raise HTTPException(status_code=409, detail={
            "error_code": "E_LINK_NOT_PAIRED",
            "message": "L'appareil déclaré ne correspond pas au jeton appairé.",
        })
    now = datetime.now(timezone.utc)
    skew_seconds = 0.0
    if req_data.client_time:
        try:
            client_dt = datetime.fromisoformat(req_data.client_time.replace("Z", "+00:00"))
            if client_dt.tzinfo is None:
                client_dt = client_dt.replace(tzinfo=timezone.utc)
            skew_seconds = round((now - client_dt).total_seconds(), 3)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={
                "error_code": "E_PARAM_OUT_OF_RANGE",
                "message": "Horodatage client_time invalide.",
            }) from exc
    return {
        "status": "alive",
        "device_id": device_id,
        "user_id": owner_user_id,
        "server_time": now.isoformat(),
        "clock_skew_seconds": skew_seconds,
        "clock_skew_warning": abs(skew_seconds) > 60.0,
    }


class LinkTransportRequest(BaseModel):
    operation_id: str
    idempotency_key: str
    command: dict[str, object]
    target_device_id: Optional[str] = None


@app.post("/api/link/transport/enqueue")
def enqueue_transport_job(
    payload: LinkTransportRequest,
    x_cadia_link_token: str | None = Header(None),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    target_device: Optional[str]
    if x_cadia_link_token:
        owner_user_id, paired_device_id, _device = _resolve_active_link_device(db, x_cadia_link_token)
        target_device = payload.target_device_id or paired_device_id
    elif authorization:
        owner_user_id = get_current_user_id(authorization=authorization, db=db)
        target_device = payload.target_device_id
    else:
        raise HTTPException(status_code=401, detail={
            "error_code": "E_LINK_NOT_PAIRED",
            "message": "Jeton Link manquant ou invalide.",
        })
    if len(json.dumps(payload.command, ensure_ascii=False).encode("utf-8")) > 256 * 1024:
        raise HTTPException(status_code=413, detail={
            "error_code": "E_PAYLOAD_TOO_LARGE",
            "message": "Commande supérieure à 256 Ko.",
        })
    for job in LINK_TRANSPORT_JOBS.values():
        if (
            job.get("user_id") == owner_user_id
            and job["status"] in ("queued", "sent", "result_unknown")
            and job["idempotency_key"] == payload.idempotency_key
        ):
            raise HTTPException(status_code=409, detail={
                "error_code": "E_PLAN_REPLAYED",
                "message": "Cette opération est déjà enregistrée.",
                "execution_mode": "SIMULATION",
            })
    job_id = f"job-{uuid.uuid4()}"
    LINK_TRANSPORT_JOBS[job_id] = {
        "user_id": owner_user_id,
        "target_device_id": target_device,
        "operation_id": payload.operation_id,
        "idempotency_key": payload.idempotency_key,
        "command": payload.command,
        "status": "queued",
        "response": None,
    }
    return {
        "status": "queued",
        "job_id": job_id,
        "user_id": owner_user_id,
        "execution_mode": "SIMULATION",
    }


@app.get("/api/link/transport/pull")
def pull_transport_job(
    wait_ms: int = 0,
    x_cadia_link_token: str | None = Header(None),
    db: Session = Depends(get_db),
):
    import time as _time

    owner_user_id, device_id, _device = _resolve_active_link_device(db, x_cadia_link_token)
    bounded_wait_s = max(0.0, min(wait_ms, 2000) / 1000.0)
    deadline = _time.monotonic() + bounded_wait_s
    while True:
        for job_id, job in LINK_TRANSPORT_JOBS.items():
            target_dev = job.get("target_device_id")
            if (
                job["status"] == "queued"
                and job.get("user_id") == owner_user_id
                and (target_dev is None or target_dev == device_id)
            ):
                job["status"] = "sent"
                return {
                    "status": "sent",
                    "job_id": job_id,
                    "operation_id": job["operation_id"],
                    "idempotency_key": job["idempotency_key"],
                    "command": job["command"],
                    "execution_mode": "SIMULATION",
                }
        if _time.monotonic() >= deadline:
            break
        _time.sleep(0.04)
    return {
        "status": "empty",
        "server_time": datetime.now(timezone.utc).isoformat(),
        "execution_mode": "SIMULATION",
    }


class LinkTransportResult(BaseModel):
    job_id: str
    status: str
    error_code: str | None = None
    error_detail: str | None = None
    cadwork_ids: list[int] = []


@app.post("/api/link/transport/result")
def receive_transport_result(
    payload: LinkTransportResult,
    x_cadia_link_token: str | None = Header(None),
    db: Session = Depends(get_db),
):
    owner_user_id, _device_id, _device = _resolve_active_link_device(db, x_cadia_link_token)
    job = LINK_TRANSPORT_JOBS.get(payload.job_id)
    if job is None or job.get("user_id") != owner_user_id:
        raise HTTPException(status_code=404, detail={
            "error_code": "E_ELEMENT_NOT_FOUND",
            "message": "Job de transport introuvable.",
        })
    if payload.status not in ("succeeded", "failed", "result_unknown"):
        raise HTTPException(status_code=422, detail={
            "error_code": "E_PARAM_OUT_OF_RANGE",
            "message": "Statut de résultat invalide.",
        })
    job["status"] = payload.status
    job["response"] = payload.model_dump()
    return {
        "status": "acknowledged",
        "job_id": payload.job_id,
        "execution_mode": "SIMULATION",
    }




@app.get("/api/usage")
def get_usage(
    project_id: str = "project_local",
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    limits = _quota_limits_for_user(db, user_id)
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
    limits = _quota_limits_for_user(db, user_id)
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
    outbound_message = scrub_identifying_data(req.message) if _should_scrub_pii(db, user_id) else req.message
    _persist_conversation_message(
        db, user_id, project_id, req.conversation_id, "user", outbound_message
    )
    result = cadia_core.propose(CoreRequest(message=outbound_message, project_id=project_id))
    input_tokens, output_tokens = _provider_usage(outbound_message, result.message)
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
    outbound_message = scrub_identifying_data(req.message) if _should_scrub_pii(db, user_id) else req.message
    _persist_conversation_message(
        db, user_id, project_id, req.conversation_id, "user", outbound_message
    )

    def events():
        yield "event: status\ndata: " + json.dumps(
            {"message": "Analyse en cours", "execution_mode": "SIMULATION"},
            ensure_ascii=False,
        ) + "\n\n"
        try:
            for fragment in cadia_core.stream_propose(
                CoreRequest(message=outbound_message, project_id=project_id)
            ):
                payload = json.dumps({"text": fragment}, ensure_ascii=False)
                yield "event: delta\ndata: " + payload + "\n\n"
        except RuntimeError as exc:
            input_tokens, output_tokens = _provider_usage(outbound_message, str(exc))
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
