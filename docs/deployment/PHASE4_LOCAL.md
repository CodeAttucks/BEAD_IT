# Phase 4 local pilot deployment

Run scripts/start-pilot.ps1 from Windows PowerShell with a compatible local Docker Compose runtime. The script generates local secrets in ignored .env.pilot. No paid service is required; verify runtime licensing for your organization. Stop with scripts/stop-pilot.ps1; volumes persist.

Frontend: http://localhost:3000/pilot. Identity administration: http://localhost:8080. Create realm beadit, public client with PKCE S256 and exact localhost redirect URI, audience beadit-api, tenant_id UUID and actor_type human claims, realm roles matching API roles. Create synthetic users only. Current UI requires a short-lived access token. Database and API are internal to Compose.

Acceptance remains pending actual container build/start, identity provisioning, authenticated API calls, tenant isolation, worker retry/recovery, browser tests and backup/restore. This is local development only, not a production or FedRAMP-authorized environment.
