# Security Findings

## Critical

### SEC-001 - Repository is public

The repository API reports `visibility: public`. Confirmed risk: proprietary source
and future data could be publicly accessible.

Required action: change repository visibility to private under authorized
administrative control.

### SEC-002 - GitHub Actions allowed actions are unrestricted

The repository API reports `allowed_actions: all`. Confirmed risk: unapproved
third-party actions can execute in CI.

Required action: restrict GitHub Actions to verified actions and pin approved
third-party actions to immutable SHAs.

## High

### SEC-003 - Required check names are not verified

No successful workflow run proves the `BEAD_IT Security Gate` or `Unit tests`
check exists on `develop`. Adding the check as required before first success could
block merges.

Required action: run workflows, verify exact check names, then configure branch
requirements.

### SEC-004 - Independent reviewer availability not confirmed

Branch protection requires one review, but an independently authorized reviewer
is not confirmed.

Required action: assign and confirm a CODEOWNERS reviewer before enforcing
independent approval.

## Medium

### SEC-005 - Application test suite absent

No test suite is present in the inspected baseline.

Required action: add focused unit and integration tests before release milestones.

### SEC-006 - Native security licensing limitations

Private-repository CodeQL and advanced security features depend on GitHub plan
and licensing.

Required action: document organization plan and enabled feature status.

## Initial workflow defects corrected

- `.env.example` is excluded from detect-secrets because it contains safe placeholders.
- CodeQL is conditional until application source exists, preventing false failure
  on the documentation-only baseline.
- CI remains intentionally blocking until a real application test suite is present.
