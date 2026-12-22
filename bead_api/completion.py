"""Durable human-initiated advisory tasks and synthetic CRM records."""
from uuid import UUID, uuid4
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from bead_api.grants import Writer, Reader, DB, check_project
from bead_api.protected_payload import encode_payload, decode_payload
from bead_api.models import AuditEvent
from bead_api.pilot import run_agent
from bead_core.pilot import Agent

router = APIRouter(prefix="/api/v1/projects")


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    agent: Agent


class CommercialRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["account", "contact", "opportunity", "support_ticket"]
    title: str = Field(min_length=1, max_length=200)
    notes: str = Field(max_length=2000)
    synthetic: Literal[True] = True


def human(actor):
    if actor.actor_type != "human":
        raise HTTPException(403, "Human initiation required")


@router.post("/{project_id}/tasks", status_code=201)
def enqueue(project_id: UUID, task: Task, actor: Writer, session: DB):
    human(actor)
    check_project(project_id, actor, session)
    args = {"id": task.id, "tenant": actor.tenant_id, "project": project_id,
            "kind": task.agent, "subject": actor.subject, "payload": task.model_dump_json()}
    row = session.execute(text("""INSERT INTO agent_tasks
        (id, tenant_id, project_id, kind, payload, created_by)
        VALUES (:id,:tenant,:project,:kind,CAST(:payload AS jsonb),:subject)
        ON CONFLICT (id) DO NOTHING RETURNING id"""), args).first()
    if row is None:
        existing = session.execute(text("""SELECT kind, created_by FROM agent_tasks
            WHERE id=:id AND tenant_id=:tenant AND project_id=:project"""), args).first()
        if existing is None or existing.kind != task.agent or existing.created_by != actor.subject:
            raise HTTPException(409, "Task identifier unavailable")
    else:
        session.add(AuditEvent(tenant_id=actor.tenant_id, actor_subject=actor.subject,
            action="task.queued", resource_type="agent_task", resource_id=task.id, details={"agent": task.agent}))
    return {"id": task.id}


@router.post("/{project_id}/tasks/{task_id}/execute")
def execute(project_id: UUID, task_id: UUID, actor: Writer, session: DB):
    human(actor)
    check_project(project_id, actor, session)
    args = {"id": task_id, "tenant": actor.tenant_id, "project": project_id}
    row = session.execute(text("""SELECT kind, completed, recommendation_id, attempts FROM agent_tasks
        WHERE id=:id AND tenant_id=:tenant AND project_id=:project FOR UPDATE"""), args).first()
    if row is None:
        raise HTTPException(404, "Task not found")
    if row.completed:
        return {"id": row.recommendation_id, "status": "pending_review"}
    if row.attempts >= 3:
        raise HTTPException(409, "Task retry limit reached")
    result = run_agent(project_id, row.kind, actor, session)
    session.execute(text("""UPDATE agent_tasks SET completed=true, recommendation_id=:recommendation
        WHERE id=:id AND tenant_id=:tenant AND project_id=:project"""), {**args, "recommendation": result["id"]})
    return {"id": result["id"], "status": "pending_review"}


@router.post("/{project_id}/commercial-records", status_code=201)
def create_commercial(project_id: UUID, record: CommercialRecord, actor: Writer, session: DB):
    human(actor)
    check_project(project_id, actor, session)
    identifier = uuid4()
    session.execute(text("""INSERT INTO commercial_records
        (id,tenant_id,project_id,kind,payload,created_by)
        VALUES (:id,:tenant,:project,:kind,CAST(:payload AS jsonb),:subject)"""),
        {"id": identifier, "tenant": actor.tenant_id, "project": project_id,
         "kind": record.kind, "payload": encode_payload(record.model_dump(mode="json"), actor.tenant_id, identifier, "commercial.payload"), "subject": actor.subject})
    session.add(AuditEvent(tenant_id=actor.tenant_id, actor_subject=actor.subject,
        action="commercial.created", resource_type="commercial_record", resource_id=identifier, details={"kind": record.kind}))
    return {"id": identifier}


@router.get("/{project_id}/commercial-records")
def list_commercial(project_id: UUID, actor: Reader, session: DB, limit: int = Query(100, ge=1, le=500)):
    check_project(project_id, actor, session)
    return [{**dict(row), "payload": decode_payload(row.payload, actor.tenant_id, row.id, "commercial.payload")} for row in session.execute(text("""SELECT id,kind,payload,stage FROM commercial_records
        WHERE tenant_id=:tenant AND project_id=:project ORDER BY id LIMIT :limit"""),
        {"tenant": actor.tenant_id, "project": project_id, "limit": limit}).mappings()]


@router.get("/{project_id}/tasks")
def list_tasks(project_id: UUID, actor: Reader, session: DB, limit: int = Query(100, ge=1, le=500)):
    check_project(project_id, actor, session)
    return [dict(row) for row in session.execute(text("""SELECT id,kind,completed,recommendation_id,created_at,attempts,available_at
        FROM agent_tasks WHERE tenant_id=:tenant AND project_id=:project
        ORDER BY created_at,id LIMIT :limit"""), {"tenant":actor.tenant_id,"project":project_id,"limit":limit}).mappings()]


class TargetScore(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    coverage_gap: float = Field(ge=0,le=100)
    fiber_proximity: float = Field(ge=0,le=100)
    public_safety: float = Field(ge=0,le=100)
    enterprise_demand: float = Field(ge=0,le=100)


@router.post("/{project_id}/target-score")
def target_score(project_id: UUID, score: TargetScore, actor: Reader, session: DB):
    check_project(project_id,actor,session)
    weights={"coverage_gap":0.4,"fiber_proximity":0.25,"public_safety":0.2,"enterprise_demand":0.15}
    contributions={key:round(value*weights[key],2) for key,value in score.model_dump().items()}
    return {"score":round(sum(contributions.values()),2),"contributions":contributions,
            "model":"synthetic-weighted-v1","advisory":True}


# Closed records remain in the register for audit and reporting.
TRANSITIONS = {
    "account": {"new": {"active"}, "active": {"inactive"}, "inactive": {"active"}},
    "contact": {"new": {"engaged"}, "engaged": {"inactive"}, "inactive": {"engaged"}},
    "opportunity": {"new": {"qualified", "lost"}, "qualified": {"proposal", "lost"},
                    "proposal": {"negotiation", "lost"}, "negotiation": {"won", "lost"}},
    "support_ticket": {"new": {"open"}, "open": {"resolved"}, "resolved": {"closed", "open"},
                       "closed": {"open"}},
}


class CommercialTransition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_stage: str = Field(min_length=1, max_length=30)
    stage: str = Field(min_length=1, max_length=30)
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("expected_stage", "stage", "reason")
    @classmethod
    def require_nonblank_value(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Transition values cannot be blank")
        return value


@router.post("/{project_id}/commercial-records/{record_id}/transition")
def transition_commercial(project_id: UUID, record_id: UUID, change: CommercialTransition,
                          actor: Writer, session: DB):
    human(actor)
    check_project(project_id, actor, session)
    args = {"id": record_id, "tenant": actor.tenant_id, "project": project_id}
    row = session.execute(text("""SELECT kind, stage FROM commercial_records
        WHERE id=:id AND tenant_id=:tenant AND project_id=:project FOR UPDATE"""), args).first()
    if row is None:
        raise HTTPException(404, "Commercial record not found")
    if row.stage != change.expected_stage:
        raise HTTPException(409, "Commercial record stage changed")
    if change.stage not in TRANSITIONS.get(row.kind, {}).get(row.stage, set()):
        raise HTTPException(422, "Invalid stage transition")
    session.execute(text("""UPDATE commercial_records SET stage=:stage
        WHERE id=:id AND tenant_id=:tenant AND project_id=:project"""),
        {**args, "stage": change.stage})
    session.add(AuditEvent(tenant_id=actor.tenant_id, actor_subject=actor.subject,
        action="commercial.transitioned", resource_type="commercial_record", resource_id=record_id,
        details={"from": row.stage, "to": change.stage, "reason": change.reason}))
    return {"id": record_id, "stage": change.stage}
