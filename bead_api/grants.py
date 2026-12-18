"""Synthetic grant register; no federal submission or external data access."""
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from bead_api.database import get_tenant_session
from bead_api.protected_payload import encode_payload, decode_payload
from bead_api.models import Project, AuditEvent
from bead_api.security import Actor, require_roles

router = APIRouter(prefix="/api/v1/projects")
Writer = Annotated[Actor, Depends(require_roles("program_manager", "tenant_admin"))]
Reader = Annotated[Actor, Depends(require_roles("viewer", "program_manager", "tenant_admin", "approver"))]
DB = Annotated[Session, Depends(get_tenant_session, scope="function")]


class GrantRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["award", "subgrantee", "obligation", "evidence", "permit", "ehp", "bsl", "cai", "fiber"]
    reference: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    source_reference: str = Field(min_length=1, max_length=1000)
    synthetic: Literal[True] = True


def check_project(project_id: UUID, actor: Actor, session: Session):
    if session.scalar(select(Project.id).where(Project.id == project_id, Project.tenant_id == actor.tenant_id)) is None:
        raise HTTPException(status_code=404, detail="Project not found")


@router.post("/{project_id}/grant-records", status_code=201)
def create_record(project_id: UUID, record: GrantRecord, actor: Writer, session: DB):
    check_project(project_id, actor, session)
    payload = record.model_dump_json()
    digest = sha256(payload.encode()).hexdigest()
    record_id = uuid4()
    session.execute(text("""INSERT INTO grant_records
        (id, tenant_id, project_id, kind, payload, digest, created_by)
        VALUES (:id, :tenant, :project, :kind, CAST(:payload AS jsonb), :digest, :subject)"""),
        {"id": record_id, "tenant": actor.tenant_id, "project": project_id,
         "kind": record.kind, "payload": encode_payload(record.model_dump(mode="json"), actor.tenant_id, record_id, "grant.payload"), "digest": digest, "subject": actor.subject})
    session.add(AuditEvent(tenant_id=actor.tenant_id, actor_subject=actor.subject,
        action="grant_record.created", resource_type="grant_record", resource_id=record_id,
        details={"digest": digest, "kind": record.kind}))
    return {"id": record_id, "digest": digest, "status": "draft"}


@router.get("/{project_id}/grant-records")
def list_records(project_id: UUID, actor: Reader, session: DB,
                 limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0, le=100000)):
    check_project(project_id, actor, session)
    rows = session.execute(text("""SELECT id, kind, payload, digest, created_at FROM grant_records
        WHERE tenant_id=:tenant AND project_id=:project ORDER BY id LIMIT :limit OFFSET :offset"""),
        {"tenant": actor.tenant_id, "project": project_id, "limit": limit, "offset": offset})
    return [{**dict(row), "payload": decode_payload(row.payload, actor.tenant_id, row.id, "grant.payload")} for row in rows.mappings()]
