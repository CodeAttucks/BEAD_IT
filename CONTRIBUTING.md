# Contributing to BEAD_IT

## Repository workflow

- Create focused feature branches from `develop`.
- Submit changes through a pull request using the repository PR template.
- Do not merge or deploy without the required review and passing checks.
- Keep generated, vendored, and dependency-managed files out of source changes
  unless an implementation milestone explicitly requires them.

## Development standards

- Use least privilege, tenant isolation, auditability, and source evidence.
- Do not commit secrets, production datasets, certificates, customer data, or
  sensitive Tribal infrastructure data.
- Use synthetic data by default.
- Add focused tests for behavior and security changes.
- Preserve human approval for reports, contracts, funding, procurement, and
  other consequential actions.
- Do not represent implementation progress as FedRAMP authorization.

## Pull request requirements

- Complete the PR template.
- Include a business justification and rollback plan.
- Run relevant unit, integration, security, and regression tests.
- Document unresolved risks and licensing limitations.
- Obtain technical and security review; obtain product-owner approval when required.
