# Security Findings

## Critical

### SEC-001 - Repository visibility was public

At the initial review, the repository API reported `visibility: public`. A later
verification on 2026-12-13 reported `visibility: private`.

Status: Resolved for source visibility. Continue to verify before publishing new
proprietary work.

### SEC-002 - GitHub Actions allowed actions are unrestricted

The repository API reports `allowed_actions: all`. Confirmed risk: unapproved
third-party actions can execute in CI.

Required action: restrict GitHub Actions to verified actions and pin approved
third-party actions to immutable SHAs.

### SEC-007 - Protected branch rules unavailable on current plan

The GitHub API returned HTTP 403 for `develop` branch protection with the message
that GitHub Pro or a public repository is required. The repository is private by
design, so changing visibility is not an acceptable workaround.

Required action: use an eligible GitHub plan or an organization ruleset that
supports private repositories; preserve human review and check requirements.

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
