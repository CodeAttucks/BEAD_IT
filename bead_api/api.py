from datetime import date, datetime, timezone
from decimal import Decimal
import csv
import io
import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from bead_api.config import settings
from bead_api.grants import router as grant_router
from bead_api.pilot import router as pilot_router
from bead_api.completion import router as completion_router
from bead_api.spatial import router as spatial_router
from bead_api.database import get_tenant_session
from bead_api.models import (
    AuditEvent,
    BudgetRecord,
    ChangeRequest,
    Contractor,
    ContractorInvoice,
    ContractorPerformance,
    ExecutiveEscalation,
    KPIValue,
    Portfolio,
    Program,
    Project,
    RAIDItem,
    Recommendation,
    ScheduleDependency,
    WorkItem,
)
from bead_api.request_limits import RequestBodyLimitMiddleware
from bead_api.security import Actor, get_current_actor, require_roles
from bead_core.executive import (
    budget_reconciliation,
    critical_path,
    forecast_completion,
    has_cycle,
    kpi_value,
    schedule_variance,
)


MAX_PAGE_SIZE = 500
MAX_GRAPH_NODES = 2000
MAX_GRAPH_EDGES = 10000
MAX_EXPORT_ROWS = 500


app = FastAPI(title=settings.app_name, version="0.3.0")
app.add_middleware(RequestBodyLimitMiddleware)
app.include_router(grant_router)
app.include_router(pilot_router)
app.include_router(completion_router)
app.include_router(spatial_router)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    portfolio_id: UUID | None = None
    program_id: UUID | None = None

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
    portfolio_id: UUID | None = None
    program_id: UUID | None = None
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


class PortfolioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)


class PortfolioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    description: str | None
    created_at: datetime


class ProgramCreate(BaseModel):
    portfolio_id: UUID
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)


class ProgramRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    portfolio_id: UUID
    name: str
    description: str | None
    created_at: datetime


class WorkItemCreate(BaseModel):
    project_id: UUID
    name: str = Field(min_length=1, max_length=200)
    wbs_code: str | None = Field(default=None, max_length=100)
    baseline_start: datetime | None = None
    baseline_finish: datetime | None = None
    current_start: datetime | None = None
    current_finish: datetime | None = None
    percent_complete: float = Field(default=0, ge=0, le=100)
    duration_days: int = Field(default=0, ge=0)
    is_milestone: bool = False


class WorkItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    name: str
    wbs_code: str | None
    baseline_start: datetime | None
    baseline_finish: datetime | None
    current_start: datetime | None
    current_finish: datetime | None
    percent_complete: float
    duration_days: int
    is_milestone: bool


class DependencyCreate(BaseModel):
    predecessor_id: UUID
    successor_id: UUID
    lag_days: int = Field(default=0, ge=-3650, le=3650)


class DependencyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    predecessor_id: UUID
    successor_id: UUID
    lag_days: int


class BudgetCreate(BaseModel):
    project_id: UUID
    category: str = Field(min_length=1, max_length=100)
    budget: float = Field(ge=0)
    commitments: float = Field(default=0, ge=0)
    actuals: float = Field(default=0, ge=0)
    forecast_at_completion: float = Field(default=0, ge=0)
    reporting_period: str = Field(min_length=1, max_length=20)


class BudgetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    category: str
    budget: float
    commitments: float
    actuals: float
    forecast_at_completion: float
    reporting_period: str


class ChangeRequestCreate(BaseModel):
    project_id: UUID
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=4000)


class ChangeRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    title: str
    description: str
    status: str
    approved_by: str | None
    decision_rationale: str | None
    created_at: datetime


class RAIDCreate(BaseModel):
    project_id: UUID
    item_type: Literal["risk", "issue", "assumption", "dependency", "decision"]
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=4000)
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    status: Literal["open", "monitoring", "closed"] = "open"
    owner: str | None = None
    due_date: datetime | None = None


class RAIDRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    item_type: str
    title: str
    description: str
    severity: str
    status: str
    owner: str | None
    due_date: datetime | None


class ContractorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ContractorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    status: str


class ContractorPerformanceCreate(BaseModel):
    contractor_id: UUID
    reporting_period: str = Field(min_length=1, max_length=20)
    score: float | None = Field(default=None, ge=0, le=100)
    missing_reason: str | None = None


class ContractorPerformanceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    contractor_id: UUID
    reporting_period: str
    score: float | None
    missing_reason: str | None


class InvoiceCreate(BaseModel):
    project_id: UUID
    contractor_id: UUID
    invoice_number: str = Field(min_length=1, max_length=100)
    amount: float = Field(ge=0)


class InvoiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    contractor_id: UUID
    invoice_number: str
    amount: float
    status: str
    approved_by: str | None
    approved_at: datetime | None


class EscalationCreate(BaseModel):
    project_id: UUID
    title: str = Field(min_length=1, max_length=200)
    rationale: str = Field(min_length=1, max_length=4000)
    severity: Literal["low", "medium", "high", "critical"]
    requested_decision: str | None = Field(default=None, max_length=4000)


class EscalationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    title: str
    rationale: str
    severity: str
    status: str
    requested_decision: str | None
    decided_by: str | None
    decided_at: datetime | None
    decision_rationale: str | None


class EscalationDecision(BaseModel):
    decision: Literal["approved", "rejected", "closed"]
    rationale: str = Field(min_length=1, max_length=4000)


class ChangeRequestDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    rationale: str = Field(min_length=1, max_length=4000)


class InvoiceApproval(BaseModel):
    decision: Literal["approved", "rejected"]
    rationale: str = Field(min_length=1, max_length=4000)


class KPICreate(BaseModel):
    project_id: UUID
    code: Literal[
        "availability",
        "mttr",
        "adoption",
        "revenue",
        "customer_experience",
        "schedule_performance",
        "budget_performance",
        "construction_progress",
        "contractor_performance",
    ]
    reporting_period: str = Field(min_length=1, max_length=20)
    calculation_method: str = Field(min_length=1, max_length=4000)
    source: str = Field(min_length=1, max_length=255)
    numerator: float | None = None
    denominator: float | None = Field(default=None, ge=0)
    missing_reason: str | None = Field(default=None, max_length=4000)


class KPIRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    code: str
    reporting_period: str
    calculation_method: str
    source: str
    numerator: float | None
    denominator: float | None
    value: float | None
    missing_reason: str | None
    last_updated_at: datetime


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
    limit: int = Query(default=100, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=100000),
) -> list[Project]:
    return list(
        session.scalars(
            select(Project)
            .where(Project.tenant_id == actor.tenant_id)
            .order_by(Project.created_at, Project.id).limit(limit).offset(offset)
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
    if payload.portfolio_id is not None:
        portfolio = session.scalar(
            select(Portfolio).where(
                Portfolio.id == payload.portfolio_id,
                Portfolio.tenant_id == actor.tenant_id,
            )
        )
        if portfolio is None:
            raise HTTPException(status_code=404, detail="Portfolio not found")
    if payload.program_id is not None:
        program = session.scalar(
            select(Program).where(
                Program.id == payload.program_id,
                Program.tenant_id == actor.tenant_id,
            )
        )
        if program is None:
            raise HTTPException(status_code=404, detail="Program not found")
        if payload.portfolio_id is not None and program.portfolio_id != payload.portfolio_id:
            raise HTTPException(status_code=422, detail="Program does not belong to portfolio")
    project = Project(
        tenant_id=actor.tenant_id,
        name=payload.name,
        portfolio_id=payload.portfolio_id,
        program_id=payload.program_id,
    )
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


@app.get("/api/v1/projects/{project_id}/recommendations", response_model=list[RecommendationRead])
def list_project_recommendations(
    project_id: UUID,
    actor: Annotated[Actor, Depends(require_roles("viewer", "program_manager", "tenant_admin", "approver", "analyst"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
    limit: int = Query(default=100, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=100000),
) -> list[Recommendation]:
    _tenant_project(session, actor, project_id)
    return list(session.scalars(select(Recommendation).where(
        Recommendation.tenant_id == actor.tenant_id,
        Recommendation.project_id == project_id,
    ).order_by(Recommendation.created_at, Recommendation.id).limit(limit).offset(offset)))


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


def _tenant_project(
    session: Session,
    actor: Actor,
    project_id: UUID,
) -> Project:
    project = session.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.tenant_id == actor.tenant_id,
        )
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@app.post("/api/v1/portfolios", response_model=PortfolioRead, status_code=status.HTTP_201_CREATED)
def create_portfolio(
    payload: PortfolioCreate,
    actor: Annotated[Actor, Depends(require_roles("executive", "tenant_admin", "program_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> Portfolio:
    portfolio = Portfolio(tenant_id=actor.tenant_id, name=payload.name.strip(), description=payload.description)
    session.add(portfolio)
    session.flush()
    _audit(session, actor, action="portfolio.created", resource_type="portfolio", resource_id=portfolio.id, details={"name": portfolio.name})
    return portfolio


@app.get("/api/v1/portfolios", response_model=list[PortfolioRead])
def list_portfolios(
    actor: Annotated[Actor, Depends(require_roles("viewer", "executive", "program_manager", "project_manager", "tenant_admin"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
    limit: int = Query(default=100, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=100000),
) -> list[Portfolio]:
    return list(session.scalars(select(Portfolio).where(Portfolio.tenant_id == actor.tenant_id).order_by(Portfolio.created_at, Portfolio.id).limit(limit).offset(offset)))


@app.post("/api/v1/programs", response_model=ProgramRead, status_code=status.HTTP_201_CREATED)
def create_program(
    payload: ProgramCreate,
    actor: Annotated[Actor, Depends(require_roles("executive", "tenant_admin", "program_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> Program:
    portfolio = session.scalar(select(Portfolio).where(Portfolio.id == payload.portfolio_id, Portfolio.tenant_id == actor.tenant_id))
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    program = Program(tenant_id=actor.tenant_id, portfolio_id=payload.portfolio_id, name=payload.name.strip(), description=payload.description)
    session.add(program)
    session.flush()
    _audit(session, actor, action="program.created", resource_type="program", resource_id=program.id, details={"name": program.name, "portfolio_id": str(payload.portfolio_id)})
    return program


@app.get("/api/v1/programs", response_model=list[ProgramRead])
def list_programs(
    actor: Annotated[Actor, Depends(require_roles("viewer", "executive", "program_manager", "project_manager", "tenant_admin"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
    limit: int = Query(default=100, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=100000),
) -> list[Program]:
    return list(session.scalars(select(Program).where(Program.tenant_id == actor.tenant_id).order_by(Program.created_at, Program.id).limit(limit).offset(offset)))


@app.post("/api/v1/work-items", response_model=WorkItemRead, status_code=status.HTTP_201_CREATED)
def create_work_item(
    payload: WorkItemCreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> WorkItem:
    _tenant_project(session, actor, payload.project_id)
    work_item = WorkItem(tenant_id=actor.tenant_id, project_id=payload.project_id, name=payload.name.strip(), wbs_code=payload.wbs_code,
                         baseline_start=payload.baseline_start, baseline_finish=payload.baseline_finish, current_start=payload.current_start,
                         current_finish=payload.current_finish, percent_complete=payload.percent_complete, duration_days=payload.duration_days,
                         is_milestone=payload.is_milestone)
    session.add(work_item)
    session.flush()
    _audit(session, actor, action="work_item.created", resource_type="work_item", resource_id=work_item.id, details={"project_id": str(payload.project_id), "name": work_item.name})
    return work_item


@app.get("/api/v1/projects/{project_id}/work-items", response_model=list[WorkItemRead])
def list_work_items(
    project_id: UUID,
    actor: Annotated[Actor, Depends(require_roles("viewer", "executive", "tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
    limit: int = Query(default=100, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=100000),
) -> list[WorkItem]:
    _tenant_project(session, actor, project_id)
    return list(session.scalars(select(WorkItem).where(WorkItem.tenant_id == actor.tenant_id, WorkItem.project_id == project_id).order_by(WorkItem.created_at, WorkItem.id).limit(limit).offset(offset)))


@app.post("/api/v1/schedule-dependencies", response_model=DependencyRead, status_code=status.HTTP_201_CREATED)
def create_dependency(
    payload: DependencyCreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> ScheduleDependency:
    predecessor = session.scalar(select(WorkItem).where(WorkItem.id == payload.predecessor_id, WorkItem.tenant_id == actor.tenant_id))
    successor = session.scalar(select(WorkItem).where(WorkItem.id == payload.successor_id, WorkItem.tenant_id == actor.tenant_id))
    if predecessor is None or successor is None:
        raise HTTPException(status_code=404, detail="Work item not found")
    if predecessor.project_id != successor.project_id:
        raise HTTPException(status_code=422, detail="Dependencies must remain within one project")
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:graph_key, 0))"),
        {"graph_key": f"{actor.tenant_id}:{predecessor.project_id}"},
    )
    items, existing = _bounded_graph(session, actor, predecessor.project_id)
    edges = [(item.predecessor_id, item.successor_id) for item in existing]
    if (payload.predecessor_id, payload.successor_id) in edges:
        raise HTTPException(status_code=409, detail="Dependency already exists")
    if len(edges) >= MAX_GRAPH_EDGES:
        raise HTTPException(status_code=413, detail="Project graph exceeds permitted edge limit")
    edges.append((payload.predecessor_id, payload.successor_id))
    if has_cycle([item.id for item in items], edges):
        raise HTTPException(status_code=422, detail="Circular dependencies are not permitted")
    dependency = ScheduleDependency(tenant_id=actor.tenant_id, predecessor_id=payload.predecessor_id, successor_id=payload.successor_id, lag_days=payload.lag_days)
    session.add(dependency)
    session.flush()
    _audit(session, actor, action="schedule_dependency.created", resource_type="schedule_dependency", resource_id=dependency.id,
           details={"predecessor_id": str(payload.predecessor_id), "successor_id": str(payload.successor_id)})
    return dependency


def _bounded_rows(session, statement, maximum):
    rows = list(session.scalars(statement.limit(maximum + 1)))
    if len(rows) > maximum:
        raise HTTPException(status_code=413, detail="Project exceeds permitted row limit")
    return rows


def _bounded_graph(session, actor, project_id):
    items = _bounded_rows(session, select(WorkItem).where(
        WorkItem.tenant_id == actor.tenant_id, WorkItem.project_id == project_id
    ), MAX_GRAPH_NODES)
    ids = {item.id for item in items}
    dependencies = _bounded_rows(session, select(ScheduleDependency).where(
        ScheduleDependency.tenant_id == actor.tenant_id,
        ScheduleDependency.predecessor_id.in_(ids),
        ScheduleDependency.successor_id.in_(ids),
    ), MAX_GRAPH_EDGES)
    return items, dependencies


@app.get("/api/v1/projects/{project_id}/critical-path")
def get_critical_path(
    project_id: UUID,
    actor: Annotated[Actor, Depends(require_roles("viewer", "executive", "tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> dict[str, object]:
    _tenant_project(session, actor, project_id)
    items, dependencies = _bounded_graph(session, actor, project_id)
    relevant_ids = {item.id for item in items}
    edges = [(dep.predecessor_id, dep.successor_id, dep.lag_days) for dep in dependencies if dep.predecessor_id in relevant_ids and dep.successor_id in relevant_ids]
    try:
        return critical_path([{"id": item.id, "duration_days": item.duration_days} for item in items], edges)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/projects/{project_id}/schedule-forecast")
def get_schedule_forecast(
    project_id: UUID,
    actor: Annotated[Actor, Depends(require_roles("viewer", "executive", "tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> dict[str, object]:
    _tenant_project(session, actor, project_id)
    items = _bounded_rows(session, select(WorkItem).where(WorkItem.tenant_id == actor.tenant_id, WorkItem.project_id == project_id), MAX_GRAPH_NODES)
    today = date.today()
    forecasts = []
    for item in items:
        if item.baseline_finish is not None:
            forecast_finish = item.current_finish.date() if item.current_finish is not None else forecast_completion(item.percent_complete, (item.current_start or item.baseline_start or datetime.combine(today, datetime.min.time())).date(), today)
            if forecast_finish is not None:
                forecasts.append({"work_item_id": str(item.id), "schedule_variance_days": schedule_variance(item.baseline_finish.date(), forecast_finish)})
    return {"as_of": today.isoformat(), "work_items": forecasts}


@app.post("/api/v1/budgets", response_model=BudgetRead, status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> BudgetRecord:
    _tenant_project(session, actor, payload.project_id)
    budget = BudgetRecord(tenant_id=actor.tenant_id, project_id=payload.project_id, category=payload.category, budget=payload.budget,
                          commitments=payload.commitments, actuals=payload.actuals, forecast_at_completion=payload.forecast_at_completion,
                          reporting_period=payload.reporting_period)
    session.add(budget)
    session.flush()
    _audit(session, actor, action="budget_record.created", resource_type="budget_record", resource_id=budget.id,
           details={"project_id": str(payload.project_id), "category": budget.category})
    return budget


@app.get("/api/v1/projects/{project_id}/budget-reconciliation")
def get_budget_reconciliation(
    project_id: UUID,
    actor: Annotated[Actor, Depends(require_roles("viewer", "executive", "tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> dict[str, object]:
    _tenant_project(session, actor, project_id)
    records = _bounded_rows(session, select(BudgetRecord).where(BudgetRecord.tenant_id == actor.tenant_id, BudgetRecord.project_id == project_id), MAX_GRAPH_NODES)
    totals = {
        "budget": sum((Decimal(str(record.budget)) for record in records), Decimal("0")),
        "commitments": sum((Decimal(str(record.commitments)) for record in records), Decimal("0")),
        "actuals": sum((Decimal(str(record.actuals)) for record in records), Decimal("0")),
        "forecast_at_completion": sum((Decimal(str(record.forecast_at_completion)) for record in records), Decimal("0")),
    }
    result = budget_reconciliation(totals["budget"], totals["commitments"], totals["actuals"], totals["forecast_at_completion"])
    return {key: str(value) for key, value in result.items()}


@app.post("/api/v1/change-requests", response_model=ChangeRequestRead, status_code=status.HTTP_201_CREATED)
def create_change_request(
    payload: ChangeRequestCreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> ChangeRequest:
    _tenant_project(session, actor, payload.project_id)
    change = ChangeRequest(tenant_id=actor.tenant_id, project_id=payload.project_id, title=payload.title, description=payload.description, status="draft")
    session.add(change)
    session.flush()
    _audit(session, actor, action="change_request.created", resource_type="change_request", resource_id=change.id, details={"title": change.title})
    return change


@app.get("/api/v1/projects/{project_id}/change-requests", response_model=list[ChangeRequestRead])
def list_change_requests(
    project_id: UUID,
    actor: Annotated[Actor, Depends(require_roles("viewer", "executive", "tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
    limit: int = Query(default=100, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=100000),
) -> list[ChangeRequest]:
    _tenant_project(session, actor, project_id)
    return list(session.scalars(select(ChangeRequest).where(ChangeRequest.tenant_id == actor.tenant_id, ChangeRequest.project_id == project_id).order_by(ChangeRequest.created_at, ChangeRequest.id).limit(limit).offset(offset)))


@app.post("/api/v1/change-requests/{change_request_id}/decision", response_model=ChangeRequestRead)
def decide_change_request(
    change_request_id: UUID,
    payload: ChangeRequestDecision,
    actor: Annotated[Actor, Depends(require_roles("executive", "tenant_admin", "approver"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> ChangeRequest:
    if actor.actor_type != "human":
        raise HTTPException(status_code=403, detail="An authorized human approver is required")
    change = session.scalar(select(ChangeRequest).where(
        ChangeRequest.id == change_request_id,
        ChangeRequest.tenant_id == actor.tenant_id,
    ).with_for_update())
    if change is None:
        raise HTTPException(status_code=404, detail="Change request not found")
    if change.status != "draft" and change.status != "submitted":
        raise HTTPException(status_code=409, detail="Change request is already decided")
    change.status = payload.decision
    change.approved_by = actor.subject
    change.decision_rationale = payload.rationale
    _audit(session, actor, action=f"change_request.{payload.decision}", resource_type="change_request",
           resource_id=change.id, details={"rationale": payload.rationale})
    return change


@app.post("/api/v1/raid", response_model=RAIDRead, status_code=status.HTTP_201_CREATED)
def create_raid(
    payload: RAIDCreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> RAIDItem:
    _tenant_project(session, actor, payload.project_id)
    item = RAIDItem(tenant_id=actor.tenant_id, project_id=payload.project_id, item_type=payload.item_type, title=payload.title,
                    description=payload.description, severity=payload.severity, status=payload.status, owner=payload.owner, due_date=payload.due_date)
    session.add(item)
    session.flush()
    _audit(session, actor, action="raid_item.created", resource_type="raid_item", resource_id=item.id, details={"item_type": item.item_type, "title": item.title})
    return item


@app.get("/api/v1/projects/{project_id}/raid", response_model=list[RAIDRead])
def list_raid(
    project_id: UUID,
    actor: Annotated[Actor, Depends(require_roles("viewer", "executive", "tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
    limit: int = Query(default=100, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=100000),
) -> list[RAIDItem]:
    _tenant_project(session, actor, project_id)
    return list(session.scalars(select(RAIDItem).where(RAIDItem.tenant_id == actor.tenant_id, RAIDItem.project_id == project_id).order_by(RAIDItem.id).limit(limit).offset(offset)))


@app.post("/api/v1/contractors", response_model=ContractorRead, status_code=status.HTTP_201_CREATED)
def create_contractor(
    payload: ContractorCreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> Contractor:
    contractor = Contractor(tenant_id=actor.tenant_id, name=payload.name.strip())
    session.add(contractor)
    session.flush()
    _audit(session, actor, action="contractor.created", resource_type="contractor", resource_id=contractor.id, details={"name": contractor.name})
    return contractor


@app.post("/api/v1/contractor-performance", response_model=ContractorPerformanceRead, status_code=status.HTTP_201_CREATED)
def create_contractor_performance(
    payload: ContractorPerformanceCreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> ContractorPerformance:
    contractor = session.scalar(select(Contractor).where(Contractor.id == payload.contractor_id, Contractor.tenant_id == actor.tenant_id))
    if contractor is None:
        raise HTTPException(status_code=404, detail="Contractor not found")
    if payload.score is None and not payload.missing_reason:
        raise HTTPException(status_code=422, detail="A missing-data reason is required when score is unavailable")
    performance = ContractorPerformance(tenant_id=actor.tenant_id, contractor_id=payload.contractor_id, reporting_period=payload.reporting_period,
                                        score=payload.score, missing_reason=payload.missing_reason)
    session.add(performance)
    session.flush()
    _audit(session, actor, action="contractor_performance.updated", resource_type="contractor_performance", resource_id=performance.id,
           details={"contractor_id": str(payload.contractor_id), "reporting_period": payload.reporting_period})
    return performance


@app.post("/api/v1/invoices", response_model=InvoiceRead, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: InvoiceCreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> ContractorInvoice:
    _tenant_project(session, actor, payload.project_id)
    contractor = session.scalar(select(Contractor).where(Contractor.id == payload.contractor_id, Contractor.tenant_id == actor.tenant_id))
    if contractor is None:
        raise HTTPException(status_code=404, detail="Contractor not found")
    invoice = ContractorInvoice(tenant_id=actor.tenant_id, project_id=payload.project_id, contractor_id=payload.contractor_id,
                                invoice_number=payload.invoice_number, amount=payload.amount, status="received")
    session.add(invoice)
    session.flush()
    _audit(session, actor, action="invoice.received", resource_type="contractor_invoice", resource_id=invoice.id,
           details={"project_id": str(payload.project_id), "invoice_number": payload.invoice_number})
    return invoice


@app.post("/api/v1/invoices/{invoice_id}/decision", response_model=InvoiceRead)
def decide_invoice(
    invoice_id: UUID,
    payload: InvoiceApproval,
    actor: Annotated[Actor, Depends(require_roles("executive", "tenant_admin", "approver"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> ContractorInvoice:
    if actor.actor_type != "human":
        raise HTTPException(status_code=403, detail="An authorized human approver is required")
    invoice = session.scalar(select(ContractorInvoice).where(
        ContractorInvoice.id == invoice_id,
        ContractorInvoice.tenant_id == actor.tenant_id,
    ).with_for_update())
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if invoice.status != "received":
        raise HTTPException(status_code=409, detail="Invoice is already decided")
    invoice.status = payload.decision
    invoice.approved_by = actor.subject
    invoice.approved_at = datetime.now(timezone.utc)
    _audit(session, actor, action=f"invoice.{payload.decision}", resource_type="contractor_invoice",
           resource_id=invoice.id, details={"decision": payload.decision, "rationale": payload.rationale})
    return invoice


@app.post("/api/v1/escalations", response_model=EscalationRead, status_code=status.HTTP_201_CREATED)
def create_escalation(
    payload: EscalationCreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> ExecutiveEscalation:
    _tenant_project(session, actor, payload.project_id)
    escalation = ExecutiveEscalation(tenant_id=actor.tenant_id, project_id=payload.project_id, title=payload.title,
                                     rationale=payload.rationale, severity=payload.severity, status="open",
                                     requested_decision=payload.requested_decision)
    session.add(escalation)
    session.flush()
    _audit(session, actor, action="escalation.created", resource_type="executive_escalation", resource_id=escalation.id,
           details={"project_id": str(payload.project_id), "title": escalation.title})
    return escalation


@app.post("/api/v1/escalations/{escalation_id}/decision", response_model=EscalationRead)
def decide_escalation(
    escalation_id: UUID,
    payload: EscalationDecision,
    actor: Annotated[Actor, Depends(require_roles("executive", "tenant_admin"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> ExecutiveEscalation:
    if actor.actor_type != "human":
        raise HTTPException(status_code=403, detail="An authorized human decision-maker is required")
    escalation = session.scalar(select(ExecutiveEscalation).where(
        ExecutiveEscalation.id == escalation_id,
        ExecutiveEscalation.tenant_id == actor.tenant_id,
    ).with_for_update())
    if escalation is None:
        raise HTTPException(status_code=404, detail="Escalation not found")
    if escalation.status != "open":
        raise HTTPException(status_code=409, detail="Escalation is already decided")
    escalation.status = payload.decision
    escalation.decided_by = actor.subject
    escalation.decided_at = datetime.now(timezone.utc)
    escalation.decision_rationale = payload.rationale
    _audit(session, actor, action=f"escalation.{payload.decision}", resource_type="executive_escalation",
           resource_id=escalation.id, details={"rationale": payload.rationale})
    return escalation


@app.post("/api/v1/kpis", response_model=KPIRead, status_code=status.HTTP_201_CREATED)
def create_kpi(
    payload: KPICreate,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
) -> KPIValue:
    _tenant_project(session, actor, payload.project_id)
    if (
        payload.numerator is None
        or payload.denominator is None
        or payload.denominator == 0
    ):
        value = None
        missing_reason = payload.missing_reason or (
            "KPI denominator is zero"
            if payload.denominator == 0
            else "Numerator or denominator unavailable"
        )
    else:
        value = kpi_value(numerator=Decimal(str(payload.numerator)), denominator=Decimal(str(payload.denominator)))
        if value is None:
            missing_reason = payload.missing_reason or "Denominator unavailable"
        else:
            missing_reason = None
    kpi = KPIValue(tenant_id=actor.tenant_id, project_id=payload.project_id, code=payload.code,
                   reporting_period=payload.reporting_period, calculation_method=payload.calculation_method,
                   source=payload.source, numerator=payload.numerator, denominator=payload.denominator,
                   value=None if value is None else float(value), missing_reason=missing_reason)
    session.add(kpi)
    session.flush()
    _audit(session, actor, action="kpi.updated", resource_type="kpi", resource_id=kpi.id,
           details={"code": kpi.code, "reporting_period": kpi.reporting_period})
    return kpi


@app.get("/api/v1/projects/{project_id}/kpis", response_model=list[KPIRead])
def list_kpis(
    project_id: UUID,
    actor: Annotated[Actor, Depends(require_roles("viewer", "executive", "tenant_admin", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
    limit: int = Query(default=100, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0, le=100000),
) -> list[KPIValue]:
    _tenant_project(session, actor, project_id)
    return list(session.scalars(select(KPIValue).where(KPIValue.tenant_id == actor.tenant_id, KPIValue.project_id == project_id).order_by(KPIValue.last_updated_at, KPIValue.id).limit(limit).offset(offset)))


@app.get("/api/v1/projects/{project_id}/export")
def export_project(
    project_id: UUID,
    actor: Annotated[Actor, Depends(require_roles("tenant_admin", "executive", "program_manager", "project_manager"))],
    session: Annotated[Session, Depends(get_tenant_session, scope="function")],
    format: Literal["json", "csv"] = "json",
):
    from fastapi.responses import Response

    project = _tenant_project(session, actor, project_id)
    work_items = _bounded_rows(session, select(WorkItem).where(WorkItem.tenant_id == actor.tenant_id, WorkItem.project_id == project_id), MAX_EXPORT_ROWS)
    raid = _bounded_rows(session, select(RAIDItem).where(RAIDItem.tenant_id == actor.tenant_id, RAIDItem.project_id == project_id), MAX_EXPORT_ROWS)
    kpis = _bounded_rows(session, select(KPIValue).where(KPIValue.tenant_id == actor.tenant_id, KPIValue.project_id == project_id), MAX_EXPORT_ROWS)
    payload = {
        "project": {"id": str(project.id), "name": project.name},
        "work_items": [{"id": str(item.id), "name": item.name, "wbs_code": item.wbs_code, "percent_complete": item.percent_complete} for item in work_items],
        "raid": [{"id": str(item.id), "item_type": item.item_type, "title": item.title, "severity": item.severity, "status": item.status} for item in raid],
        "kpis": [{"code": kpi.code, "value": kpi.value, "missing_reason": kpi.missing_reason, "source": kpi.source,
                  "reporting_period": kpi.reporting_period, "calculation_method": kpi.calculation_method,
                  "numerator": kpi.numerator, "denominator": kpi.denominator, "last_updated_at": kpi.last_updated_at.isoformat()} for kpi in kpis],
    }
    if format == "json":
        return Response(content=json.dumps(payload), media_type="application/json")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["section", "id", "name", "code", "value", "severity", "status", "missing_reason"])
    for item in payload["work_items"]:
        writer.writerow(["work_item", item["id"], item["name"], "", item["percent_complete"], "", "", ""])
    for item in payload["raid"]:
        writer.writerow(["raid", item["id"], item["title"], "", "", item["severity"], item["status"], ""])
    for item in payload["kpis"]:
        writer.writerow(["kpi", "", "", item["code"], item["value"], "", "", item["missing_reason"]])
    return Response(content=output.getvalue(), media_type="text/csv")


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
