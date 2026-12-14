# BEAD_IT AI Agent Governance

## Permitted autonomous behavior

AI agents may analyze approved data, produce structured recommendations, identify
exceptions, prepare evidence summaries, and create draft reports.

## Required human approval

Human approval is mandatory before:

- submitting federal reports;
- approving contracts or funding;
- releasing funds;
- executing procurement decisions;
- changing protected tenant data;
- changing production infrastructure; and
- exposing a recommendation outside the authorized tenant.

## Traceability requirements

Each consequential recommendation must retain the source evidence, model and
prompt version, generated timestamp, agent identity, decision rationale,
confidence or uncertainty, authorized reviewer, approval decision, and outcome.

## Security requirements

- Tenant-scoped credentials and least-privilege tool permissions.
- No autonomous shell, repository, payment, reporting, or deployment tools.
- Prompt-injection and unauthorized-tool tests for every agent version.
- Cross-tenant prompt and data leakage tests.
- Deterministic handling of missing or contradictory evidence.
- Kill switch and audit retention controlled independently of agent runtime.
