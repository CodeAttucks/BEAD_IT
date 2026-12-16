# BEAD-DEFECT-006 — SARIF configuration consistency

Baseline: develop 32add2dffb9109b90a871fe64c7adb4804403ce2. Post-merge CodeQL run 49699409020 succeeded for all three languages. PR 13 screenshot reports missing configuration `.github/workflows/codeql.yml:analyze`. Stored analysis inventory could not be accessed through the connector; obsolete configuration is not confirmed.

Explicit language categories `/language:actions`, `/language:javascript-typescript`, `/language:python` preserve distinct matrix outputs. Workflow path, job ID, pinned actions, permissions and triggers remain unchanged. No alert suppression or deletion.

Acceptance: all three PR analysis jobs succeed, verify uploaded category identities, then after owner-approved merge run develop baseline and compare a subsequent PR. If old configurations remain, repository administrator must inspect their findings before retiring them. A passing workflow alone does not prove comparison warning resolved. No paid entitlement or billing changes. Validation pending.
