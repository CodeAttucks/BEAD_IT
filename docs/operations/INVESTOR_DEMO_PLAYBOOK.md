# BEAD_IT Investor Demonstration Playbook

**Mode:** Offline/local demonstration  
**Owner:** Demonstration Lead  
**Data classification:** Synthetic demonstration data only

## 1. Objective

Demonstrate BEAD_IT's program-management and AI-PMO direction without exposing proprietary operational data, personal information, credentials, or relying on paid/live third-party services.

Clearly distinguish implemented functionality, simulated data, illustrative AI output, and roadmap capabilities. Never imply a feature is production-ready solely because it appears in a demonstration.

## 2. Demo readiness

- Confirm the approved local build and record its commit SHA.
- Confirm the repository remains private.
- Verify local application and dependencies start without paid services.
- Use synthetic Tribal broadband program, project, contractor, route, budget, milestones, risks, and CRM opportunities.
- Remove real names, addresses, contact details, credentials, tokens, and production identifiers.
- Preload a known-good demo dataset and a reset copy.
- Prepare a backup screen recording or screenshots for non-critical UI failures.
- Confirm AI recommendations are labeled as recommendations and require human approval where applicable.
- Test exports for tenant scope and sensitive-data redaction.

## 3. Suggested 15-minute story

| Time | Segment | Demonstration points |
|---|---|---|
| 0–2 min | Executive Command Center | Program health, milestones, KPI status, reporting scope |
| 2–5 min | GIS / delivery | Synthetic route, service area, project status and dependencies |
| 5–7 min | Risk / compliance | Risk register, evidence status, requirements and exceptions |
| 7–10 min | Finance | Forecast assumptions, budget variance, reconciliation |
| 10–12 min | CRM | Opportunity stages, owner, transition and audit history |
| 12–14 min | AI-PMO | Example recommendation, rationale, human review and decision record |
| 14–15 min | Executive output | Scoped report, timestamp, governance and limitations |

## 4. Presenter guidance

Use this sequence for each feature:

1. State the business problem.
2. Show the workflow and responsible user.
3. Explain the data source and whether the data is synthetic.
4. Show control points, approvals, and audit evidence.
5. State what is implemented versus illustrative or planned.

Do not promise autonomous execution, regulatory acceptance, grant eligibility, funding awards, or production security certification unless independently evidenced and authorized.

## 5. Offline failure plan

- If a service is unhealthy, stop and use the prepared static evidence.
- Do not connect a paid service or enter real credentials to recover the demo.
- Do not modify the release baseline during the presentation.
- If data is inconsistent, reset to the known-good synthetic dataset.
- Record the issue after the demo with screenshot/log evidence sanitized.

## 6. Demo acceptance checklist

- [ ] Local app launches.
- [ ] Authentication works with synthetic identity.
- [ ] Tenant scope is correct.
- [ ] GIS and project data are synthetic.
- [ ] Financial calculations have documented assumptions.
- [ ] CRM transitions and audit history are visible.
- [ ] AI output is clearly labeled and human approval is visible.
- [ ] Export succeeds and contains no secrets or sensitive data.
- [ ] Implemented capabilities are distinguished from roadmap.
- [ ] Demo reset and fallback materials are ready.

## 7. Post-demo handling

Do not distribute internal screenshots, exports, source code, or architecture details without approval. Record attendee questions, commitments, requested follow-up, and any claims requiring validation. Route potential commitments through Product and Release Authority review.
