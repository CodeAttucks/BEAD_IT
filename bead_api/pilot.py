"""Tenant-scoped advisory pilot endpoints."""
from uuid import UUID
from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from bead_api.grants import Writer, DB, check_project
from bead_api.models import Recommendation, AuditEvent
from bead_core.pilot import Agent, Scenario, forecast
from bead_core.evidence import VERSION, evaluate

router = APIRouter(prefix="/api/v1/projects")


@router.post("/{project_id}/agents/{agent}", status_code=201)
def run_agent(project_id: UUID, agent: Agent, actor: Writer, session: DB):
    check_project(project_id, actor, session)
    if actor.actor_type != "human":
        raise HTTPException(status_code=403, detail="Human initiation required")
    evidence = session.execute(text("""SELECT id,digest,kind FROM grant_records
        WHERE tenant_id=:tenant AND project_id=:project ORDER BY id LIMIT 50"""),
        {"tenant": actor.tenant_id, "project": project_id}).all()
    ref = ";".join(str(row.id) for row in evidence) or "no-evidence"
    item = Recommendation(tenant_id=actor.tenant_id, project_id=project_id,
        source_evidence_ref=ref, model_version=VERSION,
        rationale=evaluate(agent, [e.kind for e in evidence]), status="pending", proposed_by=actor.subject)
    session.add(item)
    session.flush()
    session.add(AuditEvent(tenant_id=actor.tenant_id, actor_subject=actor.subject,
        action="agent.proposed", resource_type="recommendation", resource_id=item.id,
        details={"agent": agent, "version": VERSION, "evidence": [str(row.id) + ":" + row.digest for row in evidence]}))
    return {"id": item.id, "status": "pending", "rationale": item.rationale}


@router.post("/{project_id}/financial-scenario")
def financial_scenario(project_id: UUID, scenario: Scenario, actor: Writer, session: DB):
    check_project(project_id, actor, session)
    return forecast(scenario)
