from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from bead_api.config import settings
from bead_api.database import get_tenant_session
from bead_api.models import AuditEvent, Project, Recommendation
from bead_api.request_limits import RequestBodyLimitMiddleware
from bead_api.security import Actor, get_current_actor, require_roles


app = FastAPI(title=settings.app_name, version="0.2.0")
app.add_middleware(RequestBodyLimitMiddleware)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be blank")
        return value


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    created_at: datetime


class RecommendationCreate(BaseModel):
    project_id: UUID
    source_evidence_ref: str = Field(min_length=1, max_length=2048)
    model_version: str = Field(min_length=1, max_length=200)
    rationale: str = Field(min_length=1, max_length=4000)

    @field_validator("source_evidence_ref", "model_version", "rationale")
    @classmethod
    def require_nonblank_value(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be blank")
        return value


class RecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    source_evidence_ref: str
    model_version: str
    rationale: str
    status: str
    proposed_by: str
    reviewed_by: str | None
    decision_rationale: str | None
    created_at: datetime
    reviewed_at: datetime | None


class DecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    rationale: str = Field(min_length=1, max_length=2000)

    @field_validator("rationale")
    @classmethod
    def require_nonblank_rationale(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Decision rationale cannot contain NUL characters")
        value = value.strip()
        if not value:
            raise ValueError("Decision rationale cannot be blank")
        return value


@app.get("/healthz")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/projects", response_model=list[ProjectRead])
def list_projects(
    actor: Annotated[
        Actor,
        Depends(
            require_roles(
                "viewer", "program_manager", "tenant_admin", "approver"
            )
        ),
    ],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> list[Project]:
    return list(
        session.scalars(
            select(Project)
            .where(Project.tenant_id == actor.tenant_id)
            .order_by(Project.created_at, Project.id)
        )
    )


@app.post(
    "/api/v1/projects",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    payload: ProjectCreate,
    actor: Annotated[Actor, Depends(require_roles("program_manager", "tenant_admin"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> Project:
    project = Project(tenant_id=actor.tenant_id, name=payload.name)
    session.add(project)
    session.flush()
    _audit(
        session,
        actor,
        action="project.created",
        resource_type="project",
        resource_id=project.id,
        details={"name": project.name},
    )
    return project


@app.post(
    "/api/v1/recommendations",
    response_model=RecommendationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_recommendation(
    payload: RecommendationCreate,
    actor: Annotated[
        Actor, Depends(require_roles("analyst", "program_manager", "tenant_admin"))
    ],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> Recommendation:
    project = session.scalar(
        select(Project).where(
            Project.id == payload.project_id,
            Project.tenant_id == actor.tenant_id,
        )
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    recommendation = Recommendation(
        tenant_id=actor.tenant_id,
        project_id=project.id,
        source_evidence_ref=payload.source_evidence_ref,
        model_version=payload.model_version,
        rationale=payload.rationale,
        status="pending",
        proposed_by=actor.subject,
    )
    session.add(recommendation)
    session.flush()
    _audit(
        session,
        actor,
        action="recommendation.created",
        resource_type="recommendation",
        resource_id=recommendation.id,
        details={
            "project_id": str(project.id),
            "source_evidence_ref": recommendation.source_evidence_ref,
            "model_version": recommendation.model_version,
            "rationale": recommendation.rationale,
        },
    )
    return recommendation


@app.post(
    "/api/v1/recommendations/{recommendation_id}/decision",
    response_model=RecommendationRead,
)
def decide_recommendation(
    recommendation_id: UUID,
    payload: DecisionRequest,
    actor: Annotated[Actor, Depends(require_roles("approver", "tenant_admin"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> Recommendation:
    if actor.actor_type != "human":
        raise HTTPException(
            status_code=403,
            detail="An authorized human approver is required",
        )
    recommendation = session.scalar(
        select(Recommendation).where(
            Recommendation.id == recommendation_id,
            Recommendation.tenant_id == actor.tenant_id,
        ).with_for_update()
    )
    if recommendation is None:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    if recommendation.proposed_by == actor.subject:
        raise HTTPException(
            status_code=403,
            detail="The recommendation author cannot approve their own recommendation",
        )
    if recommendation.status != "pending":
        raise HTTPException(status_code=409, detail="Recommendation is already decided")

    recommendation.status = payload.decision
    recommendation.reviewed_by = actor.subject
    recommendation.decision_rationale = payload.rationale
    recommendation.reviewed_at = datetime.now(timezone.utc)
    _audit(
        session,
        actor,
        action=f"recommendation.{payload.decision}",
        resource_type="recommendation",
        resource_id=recommendation.id,
        details={"rationale": recommendation.decision_rationale},
    )
    return recommendation


def _audit(
    session: Session,
    actor: Actor,
    *,
    action: str,
    resource_type: str,
    resource_id: UUID,
    details: dict[str, str],
) -> None:
    session.add(
        AuditEvent(
            tenant_id=actor.tenant_id,
            actor_subject=actor.subject,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
        )
    )
