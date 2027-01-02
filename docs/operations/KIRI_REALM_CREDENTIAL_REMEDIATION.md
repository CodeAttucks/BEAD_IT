# Isolated Kiri realm-import credential remediation

**Scope:** CodeQL clear-text storage alert in `deployment/realm.py`.
The previous generator wrote the initial synthetic account passwords into the
runtime realm import volume. Access restriction reduced exposure, but did not
remove the clear-text copy. This change hashes each generated password with
PBKDF2-HMAC-SHA256 (600,000 iterations, random 128-bit salt, 256-bit verifier),
using Keycloak's credentialData/secretData import representation. The generated
file is written owner-only and atomically replaced; the compose initializers
assign the Keycloak runtime UID. Keycloak remains responsible for normal login
and subsequent credential handling. No hard-coded password or live identity
data enters the repository.

Reference: Keycloak Server Administration Guide (password hashing policy);
the upstream PBKDF2 provider verifies salted credentials by their encoded
secret data. The CI acceptance uses the pinned Keycloak 26.4.7 image and a
fresh disposable realm: wrong-password denial and both generated users' actual
authorization-code/PKCE login and tenant claims must pass. Do not substitute
the Python unit test for this integration result.

## Operate only after recovery acceptance

1. Complete the authenticated isolated recovery drill and retain its sanitized
   matching PASS evidence. Compare the encrypted archive with a separately
   stored offline copy before disposing of any backup. Do not print it.
2. Review and merge the credential remediation PR only after CI, DevSecOps and
   CodeQL succeed. Update the clean isolated worktree to reviewed develop.
3. From Windows PowerShell, inspect the current isolated realm import without
   returning its contents:

```powershell
Set-Location "$HOME\Downloads\BEAD_IT-KIRI-TLS"
.\scripts\refresh-kiri-realm-import.ps1
```

The helper reports counts of plaintext, hashed and invalid credentials and
file permissions. It checks the running identity's exact compose labels and
read-only realm import mount. It does not examine the database, credentials,
or original pilot.

4. If the original import still contains plaintext, apply only after the
   matching archive restore evidence passes. Substitute the original backup
   directory's 12-character ID (not the new disposable restore ID):

```powershell
.\scripts\refresh-kiri-realm-import.ps1 -Apply -RecoveryRunId '0123456789ab'
```

The guard verifies the retained encrypted archive's SHA-256 matches a successful
recovery evidence file, then runs only the isolated project's realm-init
one-shot service. The live identity container, DB, realm, accounts, and
application remain unchanged. The post-check must report zero plaintext,
two hashed credentials, zero invalid credentials, and owner-only permission.
If this fails, stop and review; do not restart or re-import Keycloak.

5. Sign in through the existing HTTPS dashboard with Pilot-1 and Pilot-2, check
   each scoped project list, sign out, and authenticate the independent
   Pilot-2 approver. Existing accounts remain authoritative in the restored
   database, not the import file. Do not rerun import into a populated realm.

## Remaining security work

- CodeQL clearance requires a successful new scan and verification of the
  finding status. Do not dismiss the alert or change repository visibility
  or billing merely to get a green check.
- The former plaintext bytes may remain in older backups, filesystem
  remnants, or the legacy pilot's import volume. The encrypted recovery
  archive is intentionally preserved, not rewritten or disclosed. Do not
  assume file replacement securely erases prior bytes. Complete an approved
  credential rotation and session revocation procedure for exposed or
  potentially exposed credentials, then create and validate a replacement
  encrypted backup before retiring older material under the retention policy.
- This change removes the duplicate plaintext import copy; the primary
  restricted local environment remains required for controlled bootstrap and
  recovery. Never display or commit it. Production secrets management and
  the legacy pilot are separate gates.
- This procedure is not proof of public production readiness.
