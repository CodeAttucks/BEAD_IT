# Kiri HTTPS cold backup and recovery drill

**Scope:** owner-authorized, isolated **synthetic** `beadit-kiri-tls` only.
Do not apply to the original localhost pilot, Kubernetes, a shared host or
production. This procedure uses temporary downtime of port 9443; do not proceed
without the owner's explicit maintenance-window approval. Close browser tabs and
stop all manual tests and Certbot/DuckDNS operations during the snapshot.

## Preconditions

- Use the approved Windows computer, reviewed clean deployment worktree, Docker
  context `kiri`, and previously installed existing images. No new cloud, paid
  services, certificate issuance, DNS updates or exposed ports.
- Verify free Docker disk space and host memory; the temporary recovery DBs and
  Keycloak run concurrently with the resumed source. The archive is compressed
  in memory, capped at 256 MiB compressed and 6 GiB unpacked. Large datasets
  require a separately designed streaming backup procedure.
- Use an owner-controlled encrypted host/storage device and a password manager.
  Generate a unique high-entropy printable ASCII passphrase (32–128 characters)
  and retain it independently of the backup. A lost passphrase cannot be reset.
  Do not use a transcript/debug log, screen share, or paste secrets into chat.
- The archive contains sensitive database/identity data, all seven source
  volumes, ACME account and TLS private key, the initial realm import and
  restricted deployment environment/field keys. AES-256-GCM authenticates
  ciphertext and header; scrypt with fresh salt derives its key. No plaintext
  archive is written to Windows. Temporary restored data is plaintext in
  disposable Docker volumes protected by the host boundary; deletion is not
  guaranteed secure erasure, so host storage encryption matters.

## Run (PowerShell only)

From the reviewed merged worktree:

```powershell
Set-Location "$HOME\Downloads\BEAD_IT-KIRI-TLS"
.\scripts\backup-restore-kiri-tls.ps1 -ApprovedMaintenance
```

The wrapper validates exact container labels, source mounts, published ports and
images. It records existing signing JWKS, prompts privately for the new recovery
passphrase twice, creates an ACL-restricted local backup directory, stops only
the named TLS project's services, computes read-only table counts and SHA-256
content digests after writers stop, stops both DBs cleanly, and checks for
running consumers of any source volumes. The archive helper mounts every
source volume read-only and refuses a running PostgreSQL data directory.
Authenticates and encrypts in memory, saves an encrypted archive and records
its hash. The original localhost pilot is never stopped.

The wrapper restarts the original HTTPS stack in dependency order and checks
normal trusted HTTPS, discovery, dashboard/session and admin/master denials.
The restore takes place after source restart, from the actual saved encrypted
archive copied into a network-none helper, into new randomized disposable
volumes only. Both restored databases start with their captured image IDs and
no published ports, network none; validation helpers share only the respective
restore namespace. Read-only counts/content hashes of 19 application and nine
identity tables must match the source checkpoint. It checks all 19 forced
RLS tables, actual restored app-role two-tenant reads, all encrypted grant and
commercial payloads (at least one required), wrong-tenant and missing-key
denials, independent approver attributes and role, TLS cert/key/hostname/date,
and matching ACME lineage/account state. A restored Keycloak process starts in
its restored DB's private namespace and must return the original signing JWKS.
No restored worker, application server, edge, frontend or external effects start.

The wrapper removes only disposable resources it created and retains the
encrypted host archive. If it reports a failure, do not retry blindly,
delete source volumes or run prune. Copy only the sanitized PASS/FAIL lines
or resulting recovery-evidence.json to the release evidence system (not the
archive, environment file, passphrase, signing material, raw logs or paths).

## Resume an interrupted recovery from an existing encrypted archive

If the backup was saved and the HTTPS source was restarted but a disposable
restore failed, preserve the archive. Do not repeat the downtime or reuse any
previous disposable resources. After reviewing and merging the updated
wrapper, locate the original 12-character run ID in the restricted backup
directory name `kiri-<run-id>`. From the updated clean worktree, run (replace
the illustrative ID with the actual original ID):

```powershell
.\scripts\backup-restore-kiri-tls.ps1 -ResumeRunId '0123456789ab'
```

Enter the **existing** passphrase for that archive; no new passphrase or
maintenance approval is requested. Resume verifies the running source HTTPS,
uses fresh random restore resources, authenticates the retained encrypted
archive, loads its original database digests and exact image IDs, and compares
restored data to those archived baselines. No current source data replaces the
baseline and no source services stop. Retain the original archive and previous
logs privately. Resume emits a separately named sanitized
`recovery-evidence-<new-run-id>.json`; maintenance duration remains null because
the resumed run did not measure the original outage. Restore-validation duration
is measured normally. Do not claim offline copy verification until completed.

## If the source restart needs manual assistance

The wrapper attempts source restart in finally if maintenance was interrupted.
If that fails, use only the exact existing stack, not a rebuild or volume
reset. Inspect its status privately first:

```powershell
Set-Location "$HOME\Downloads\BEAD_IT-KIRI-TLS"
$envFile = Join-Path $env:LOCALAPPDATA 'BEAD_IT\kiri-trusted-tls\.env.kiri-tls'
docker --context kiri compose -f compose.kiri-tls.yaml -p beadit-kiri-tls --env-file $envFile ps -a
docker --context kiri compose -f compose.kiri-tls.yaml -p beadit-kiri-tls --env-file $envFile up -d --no-build --pull never
```

Do not perform `down -v`, prune, or change any secret. Review errors privately
and sanitize them before sharing.

## Retention and acceptance

The backup artifact is `kiri-recovery.enc` in the restricted LOCALAPPDATA
directory reported by the wrapper. Keep the passphrase separate; copy the
encrypted file to an owner-controlled encrypted offline drive and compare
its SHA-256 hash with the original (a separate off-host copy is necessary for
host-loss recovery). Retain exact source image versions/IDs for compatible
physical recovery. Physical PostgreSQL snapshots require compatible same-major
PostgreSQL and PostGIS binaries and architecture; they are not upgrade media.
The encrypted metadata contains captured IDs, snapshot UTC and digests.

Record the recovery point, measured maintenance interval and restore-validation
duration, and offline copy hash match. No RPO/RTO service-level objective is
implied: the timestamp defines this drill's recovery point, elapsed validation
is not a full production service RTO. Agree separate owner objectives and
backup cadence. This is a data/identity/TLS recovery drill; full replacement-host
boot and post-recovery browser/end-to-end acceptance are separate. Manual
certificate renewal is not automated by this procedure.

Retain evidence in the release gate, and require explicit approval before
public deployment. If credentials/keys have been compromised, backups alone
do not remediate their exposure.

