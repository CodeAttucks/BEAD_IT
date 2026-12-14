# BEAD_IT Development Instructions

BEAD_IT is proprietary software owned by Owl Eyes Consulting LLC. Use synthetic data
unless the product owner explicitly authorizes production or customer data.

## Engineering requirements

- Preserve tenant isolation and add authorization tests for every protected operation.
- Use least-privilege access and audit consequential decisions and approvals.
- Never automatically submit federal reports, approve contracts, release funding,
  execute procurement decisions, or grant production access.
- Preserve source evidence, model version, decision rationale, and human approval
  history for AI-assisted recommendations.
- Protect Tribal data sovereignty and tenant-specific information.
- Do not represent the platform as FedRAMP authorized without formal authorization.

## Repository workflow

- Develop changes on focused feature branches from `develop`.
- Merge to `develop` through pull requests with security checks passing.
- Merge to `main` only through reviewed release pull requests.
- Do not commit secrets, private certificates, production datasets, customer data,
  or sensitive Tribal infrastructure data.
- Keep dependencies pinned and update GitHub Actions using immutable commit SHAs
  when production workflows are finalized.

## Validation

- Inspect repository instructions and existing conventions before implementation.
- Run the smallest relevant test suite during each milestone, then the broader suite
  when the change affects shared behavior.
- Run security checks and report licensing gaps, false positives, and blockers.
