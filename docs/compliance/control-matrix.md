# BEAD_IT Preliminary Control Matrix

This matrix records preliminary repository controls and does not claim compliance
or authorization.

| Control family | ID | Planned implementation | Evidence | Status |
|---|---|---|---|---|
| Access Control | AC-3 | Tenant authorization and protected source branches | Application tests and branch settings | Not implemented |
| Access Control | AC-5 | Independent pull request review | CODEOWNERS and branch protection | Partial |
| Audit and Accountability | AU-2, AU-12 | GitHub history and application audit events | Workflow and application logs | Partial |
| Configuration Management | CM-3, CM-5, CM-6 | Protected changes and CODEOWNERS | Pull request history | Partial |
| Identification and Authentication | IA-5 | Secret detection and OIDC design | Secret scans and auth configuration | Partial |
| Risk Assessment | RA-5 | CodeQL, Bandit, dependency audits | Workflow results | Partial |
| System and Services Acquisition | SA-11 | Automated testing and code review | CI workflow and test reports | Partial |
| System and Information Integrity | SI-2, SI-4 | Dependency updates and security alerts | Dependabot and SOC roadmap | Partial |
| Assessment, Authorization, Monitoring | CA-7 | Scheduled security workflows | GitHub Actions schedule | Not verified |

Native secret scanning and push protection are enabled for the private-repository
target, but the current repository is public and licensing or plan behavior must
be confirmed by the organization owner.
