# Kiri trusted HTTPS — synthetic investor pilot (SEC-015B)

**Scope:** repository configuration only until the owner approves execution on an
owner-authorized Windows computer. No Azure, paid resources, tunnel, router port
forward, public application listener, or CA installation. Keep the current Kiri
pilot on localhost:3000 and Keycloak 8443; this is a separate project and fresh
synthetic data, not a migration of the current database or identity volume.

## Design and prerequisites

Reserve one available dedicated free DuckDNS hostname (example only:
`beadit-pilot-example.duckdns.org`). Do not assume this example is available.
DNS-01 validates a public TXT record, so no inbound Internet connection is
needed. The certificate (and hostname via certificate transparency) is public;
the application is not. The owner must approve the DNS provider and its
account-level credential handling; do not use a label shared with other services.

- DuckDNS account/label: https://www.duckdns.org/about.jsp and
  https://www.duckdns.org/spec.jsp (TXT update API).
- DNS validation: https://letsencrypt.org/docs/challenge-types/
- Manual Certbot: https://eff-certbot.readthedocs.io/en/stable/using.html
- Caddy explicit certificate: https://caddyserver.com/docs/caddyfile/directives/tls

Reserve port TCP 9443 on loopback, **not** TCP 443, 6443 or 8443.
The operator found TCP 443 in use by WSL relay; leave that process running.
The existing pilot and K3s can remain unchanged. If port 9443 is occupied,
stop and review a revised port plan (public origin, redirect, issuer and
gateway must agree). DNS-01 uses the hostname only, not the HTTPS port.
Check available
CPU/memory/disk; the extra PostgreSQL and Keycloak instances may exceed Kiri's
capacity. A controlled old-pilot shutdown is a separate owner decision. Do not
stop or remove the current project, backups, or volumes as a deployment step.

Only Caddy publishes a port, on `127.0.0.1:9443`. Keycloak uses a separate
PostgreSQL database and non-superuser login; its management/admin endpoints and
master realm are excluded from the public-facing proxy. The browser uses
`https://<reserved-host>:9443/pilot`, same-origin session APIs and realm endpoints.
The frontend/API use HTTP on segmented, private Docker bridge networks for
internal token exchange/JWKS; the external issuer remains HTTPS. The proxy
terminates TLS and overwrites forwarded protocol/port, and Keycloak trusts
only the gateway IP. This is a single-host pilot trust boundary, not a
production zero-trust or high-availability deployment. Do not expose remotely.

The project source and prior credentials must be reviewed for leakage. Fresh
secrets for this project do not rotate exposed credentials in the older pilot.
Complete the credential rotations, existing-pilot encryption migration, session
revocation and recovery evidence separately. Do not commit, print or share any
credential, private key, account token, backup or environment file.

## 1. Owner chooses hostname and validates local resolution

On an authorized machine, open DuckDNS and register a fresh label. In its
dashboard set the IPv4 address to `127.0.0.1`; do not use your public WAN IP.
Verify neither A nor AAAA sends users to a real external address. Some resolvers
or managed networks block loopback DNS. If the DNS update/resolution is refused,
an owner-approved hosts entry mapping only that FQDN to 127.0.0.1 is an
alternative; that may require Windows administrator rights. Do not bypass
corporate policy or add a root CA. A browser-visible hostname is required for
same-origin SSO; `curl --resolve` alone does not configure browser DNS.

In your normal PowerShell window:

```powershell
Set-Location "$HOME\Downloads\BEAD_IT-PILOT"
$pilotHost = (Read-Host "Enter your reserved DuckDNS hostname").Trim().ToLowerInvariant()
Resolve-DnsName $pilotHost -Type A
Resolve-DnsName $pilotHost -Type AAAA -ErrorAction SilentlyContinue
Get-NetTCPConnection -LocalPort 9443 -State Listen -ErrorAction SilentlyContinue
docker --context kiri ps
docker --context kiri network ls
docker --context kiri info --format '{{.NCPU}} CPUs; {{.MemTotal}} bytes memory'
```

Check existing Docker networks for subnet overlap with 172.30.90.0/24.
Verify `$pilotHost` is the label you control before any certificate request.
No actual hostname is assigned by this PR.

## 2. Certificate issuance (manual, DNS only)

Owner approval is required to contact the DNS provider and Let's Encrypt
with the chosen label. Use an approved email for ACME registration. Do not
paste DNS tokens in commands, screenshots, URLs, GitHub issues, or chat.
Do not run PowerShell transcript/debug logging during credential steps.

Use the separately named ACME account volume; no server ports are published.
Obtain a staging certificate first in a **different** staging volume to validate
DNS; do not copy it to the serving volume. Verify current pinned images and
their digests/security before pulling/running them.

```powershell
docker --context kiri volume create beadit-kiri-acme-staging
docker --context kiri run --rm -it --mount type=volume,source=beadit-kiri-acme-staging,target=/etc/letsencrypt certbot/certbot:v5.11.0 certonly --staging --manual --preferred-challenges dns --cert-name beadit -d $pilotHost
```

When Certbot prompts for a TXT value, open **another PowerShell window** in
the project, set `$pilotHost` to the same owned hostname, and run:

```powershell
$challenge = Read-Host "Enter the TXT value displayed by Certbot"
.\scripts\set-kiri-duckdns-challenge.ps1 -Hostname $pilotHost -Challenge $challenge
Resolve-DnsName "_acme-challenge.$pilotHost" -Type TXT -Server 1.1.1.1
```

The helper prompts securely for the account token and never prints the URL.
It normalizes Windows PowerShell byte-array or text responses; it distinguishes
provider rejection from HTTPS failure without logging credential-bearing URLs.
On an authorized computer with no enforced execution policy, use a session-only
RemoteSigned policy if required; do not change machine or user policies.
Confirm the returned TXT value matches Certbot (allow DNS propagation).
Then press Enter in Certbot. After staging succeeds, clear the TXT value with
`.\scripts\set-kiri-duckdns-challenge.ps1 -Hostname $pilotHost -Clear`.
Do not run overlapping challenges on the label.

Repeat using the real ACME endpoint and a new persistent account volume:

```powershell
docker --context kiri volume create beadit-kiri-acme
docker --context kiri run --rm -it --mount type=volume,source=beadit-kiri-acme,target=/etc/letsencrypt certbot/certbot:v5.11.0 certonly --manual --preferred-challenges dns --cert-name beadit -d $pilotHost
```

Repeat TXT setting, verification and cleanup for this new challenge. Wait for
success before copying the server certificate and key. Treat the ACME volume
as highly sensitive; never attach it to the gateway. The following helper
uses no network and copies only dereferenced certificate/key (not ACME account
credentials) to a dedicated volume:

```powershell
docker --context kiri volume create beadit-kiri-public-tls
docker --context kiri run --rm --network none --mount type=volume,source=beadit-kiri-acme,target=/acme,readonly --mount type=volume,source=beadit-kiri-public-tls,target=/certs alpine:3.22 sh -ec 'umask 077; test -s /acme/live/beadit/fullchain.pem; test -s /acme/live/beadit/privkey.pem; cp -L /acme/live/beadit/fullchain.pem /certs/fullchain.pem.new; cp -L /acme/live/beadit/privkey.pem /certs/privkey.pem.new; chmod 600 /certs/privkey.pem.new; mv /certs/fullchain.pem.new /certs/fullchain.pem; mv /certs/privkey.pem.new /certs/privkey.pem'
if ($LASTEXITCODE -ne 0) { throw "Certificate copy failed" }
```

Private key remains in Docker volumes, never in Git or in the build context.

## 3. Generate isolated synthetic credentials and build

After review and merge, update to the approved commit, preserving existing
local Kiri modifications with the established stash workflow. Do not reuse
`.env.pilot` or the existing live DB, identity, realm or backup volumes.

```powershell
.\scripts\prepare-kiri-trusted-tls.ps1 -Hostname $pilotHost
$envFile = Join-Path $env:LOCALAPPDATA 'BEAD_IT\kiri-trusted-tls\.env.kiri-tls'
docker --context kiri compose -f compose.kiri-tls.yaml -p beadit-kiri-tls --env-file $envFile config --quiet
if ($LASTEXITCODE -ne 0) { throw "Compose validation failed" }
docker --context kiri compose -f compose.kiri-tls.yaml -p beadit-kiri-tls --env-file $envFile build
if ($LASTEXITCODE -ne 0) { throw "Build failed" }
```

The script generates unique secrets once, sets a restricted Windows ACL and
refuses to overwrite. Local administrators and Docker daemon administrators
still have broad access; do not run on an untrusted borrowed system.
Verify the frontend build uses the reserved HTTPS origin; rebuilding is
required if changing it. Docker access and logs are sensitive. Only use
`config --quiet`, not unredacted config, inspect environment or secret output.

After explicit owner authorization to start the isolated local stack:

```powershell
docker --context kiri compose -f compose.kiri-tls.yaml -p beadit-kiri-tls --env-file $envFile up -d
if ($LASTEXITCODE -ne 0) { throw "Deployment failed" }
docker --context kiri compose -f compose.kiri-tls.yaml -p beadit-kiri-tls --env-file $envFile ps
```

First startup may take several minutes. Verify both database services,
bootstrap, realm import, identity, API, worker and frontend. Database health
checks require TCP on 127.0.0.1:5432: a fresh PostGIS image may temporarily
accept only local socket connections while creating its database. If
`identity-db-init` exits with connection refused, inspect a sanitized error
category and verify TCP readiness and authenticated connectivity on the
isolated project network before retrying `up -d`. Do not reset credentials,
change authentication or delete volumes. If TCP/authentication still fails,
stop and diagnose before retrying. The import volume
contains a restricted initial realm file with passwords; protect it. Imported
realm credentials are persistent; changing env values alone does not rotate
them. Retrieve the two generated pilot passwords privately on the owner
machine through an approved local credential manager; never paste or publish.

## 4. Acceptance evidence (fresh synthetic data only)

```powershell
$origin = "https://${pilotHost}:9443"
$mapping = "${pilotHost}:9443:127.0.0.1"
curl.exe --resolve $mapping --fail --silent --show-error "$origin/realms/beadit/.well-known/openid-configuration" |
    ConvertFrom-Json | Select-Object issuer, authorization_endpoint, token_endpoint, jwks_uri
curl.exe --resolve $mapping --fail --silent --show-error -o NUL -w "Dashboard HTTP %{http_code}" "$origin/pilot"
curl.exe --resolve $mapping --silent --show-error -o NUL -w "Admin HTTP %{http_code}" "$origin/admin/"
curl.exe --resolve $mapping --silent --show-error -o NUL -w "Master HTTP %{http_code}" "$origin/realms/master/.well-known/openid-configuration"
curl.exe --resolve $mapping --silent --show-error -o NUL -w "Session HTTP %{http_code}" "$origin/api/pilot-session"
```

Expected: trusted TLS without `--cacert` or `-k`; discovery exact issuer
`$origin/realms/beadit`, dashboard & session 200, admin and master 404.
Also verify normalized and encoded admin/master path variants are rejected, unauthenticated API action 401, wrong origin/host 403 and
unsupported paths rejected. Test through the actual browser without
certificate warnings: sign in Pilot-1, sign out through Keycloak, sign in
Pilot-2 in the same browser, switch back, confirm identity indicator and
tenant boundary; old session cookie must fail. Test exact registered callback,
invalid state, PKCE, Secure HttpOnly cookie, expiry and logout. Use the signed-in Project workspace to load tenant-scoped projects and create a
fresh synthetic project by name. Generic `/projects` proxy access remains
read-only; the dedicated name-only `create-project` action forwards to the
existing API authorization and audit path. The client cannot supply a tenant,
project UUID, portfolio, program, or arbitrary API path for creation. Verify
viewer denial and cross-tenant access separately. Do not recreate a project
just because a network response failed: load the list first.
Never import legacy pilot data or encryption keys for this test.

Record sanitized certificate issuer, SAN, expiry, fingerprint, HTTP outcomes,
container ports and regression counts, no full token/cookie/credential output.
Inspect that Caddy alone binds loopback 9443, old pilot is unchanged and no
router, firewall or cloud changes were made. From a second device confirm the
service isn't reachable over LAN. Review full CI, DevSecOps, CodeQL, image
vulnerabilities, branch and repository visibility controls; currently no
production GO is established. No claims of FedRAMP approval.

## 5. Renewal, rollback and release gates

Manual DNS-01 issuance is **not automatic renewal**. Assign an owner and
expiry check at least weekly; schedule renewal proactively before the actual
expiry (for example 30 days ahead). Repeat the real Certbot command and DNS
challenge when renewal is due, then repeat certificate copy and restart only
`edge` in the named Kiri TLS project; retest without trust overrides. Keep a
secure offline backup of current certificate/ACME volumes and the independent
field key ring; validate restore. Do not copy a staging certificate to serving.

Rollback: stop only the isolated project, preserving volumes and secret file:
```powershell
docker --context kiri compose -f compose.kiri-tls.yaml -p beadit-kiri-tls --env-file $envFile stop
docker --context kiri ps
```
Never use `down -v`, prune, or overwrite the previous pilot. If a certificate
or DNS credential is compromised, revoke/rotate it through the issuer/provider.
Restore the safe local pilot configuration without importing unrestricted CA.

Required before external launch: complete legacy credential/key remediation,
repository protection, tenant/RLS and key recovery acceptance, load, monitoring,
operational recovery, human decision/audit UAT and explicit security/product
owner approval. This plan is deliberately laptop-local; remote investor access
requires a separate approved architecture, budget and security review.
