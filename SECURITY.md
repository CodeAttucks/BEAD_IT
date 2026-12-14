# Security Policy

## Supported repository state

BEAD_IT is proprietary software owned by Owl Eyes Consulting LLC. Security fixes and
vulnerability reports should be handled through a private, authorized channel.

## Reporting a vulnerability

Do not disclose vulnerabilities in public issues or pull requests. Report them to
the repository owners through an approved private support or security contact.
Include the affected component, reproduction steps, impact, and available logs.

## Repository security baseline

- Keep repository access private until an explicit release decision is approved.
- Require pull requests for `main` and `develop`.
- Require independent review for security-sensitive changes.
- Block force pushes and branch deletion.
- Run the BEAD_IT security gate before merge.
- Run secret detection, Python security analysis, dependency auditing, tests, and
  CodeQL analysis.
- Keep third-party production data, credentials, certificates, and Tribal data out
  of source control.
- Never represent repository controls or documented alignment as FedRAMP authorization.

## Human approval requirements

AI-generated recommendations and automated repository controls must not submit
federal reports, approve contracts, release funding, or execute procurement actions.
Consequential actions require explicit authorized human approval and preserved evidence.
