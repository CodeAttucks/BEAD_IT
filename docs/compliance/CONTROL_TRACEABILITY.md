# NIST and FedRAMP Control Traceability

This register is a readiness baseline, not evidence of FedRAMP compliance or authorization.

| Control | Implementation | Evidence source | Verification status |
|---|---|---|---|
| AC-3 Access Enforcement | Planned tenant and application authorization | Application tests and access logs | Not implemented |
| AC-5 Separation of Duties | Pull request review and CODEOWNERS | Branch protection and review history | Partial |
| AC-6 Least Privilege | Workflow permissions and role design | Workflow YAML and repository settings | Partial |
| AU-2/AU-12 Audit Events | GitHub and planned application audit logs | GitHub audit and application evidence | Partial |
| CM-3, CM-5, CM-6 Change Control | Protected branches and reviewed changes | Pull request history | Partial |
| IA-5 Authenticator Management | Secret scanning and OIDC design | Security settings and secret scans | Partial |
| RA-5 Vulnerability Monitoring | CodeQL, Bandit, pip-audit, Dependabot | Security workflow runs | Not verified |
| SA-11 Developer Testing | CI and security workflows | GitHub Actions results | Not verified |
| SI-2 Flaw Remediation | Dependabot and remediation backlog | Dependabot alerts and PRs | Not implemented |
| SI-4 System Monitoring | Datadog and OpenTelemetry roadmap | Production integration evidence | Not implemented |
| CA-7 Continuous Monitoring | Scheduled workflows | Scheduled workflow executions | Not verified |

## Licensing and implementation limitations

- Advanced private-repository security features depend on GitHub plan and organization licensing.
- Repository controls do not prove runtime, infrastructure, tenant, or AI-agent controls.
- Formal system categorization, SSP, control implementation statements, POA&M,
  evidence collection, and authorization assessment remain future work.
