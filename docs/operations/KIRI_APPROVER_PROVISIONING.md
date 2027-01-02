# Controlled synthetic human approver — Kiri HTTPS pilot

Owner approval is required for this procedure. It applies only to the
already-running isolated project `beadit-kiri-tls`, never the legacy pilot
or a production identity provider. The realm is `beadit`; the one new
account is `pilot-2-approver`, restricted to tenant
`22222222-2222-4222-8222-222222222222`, actor type human, role approver.
The existing two program-manager users are not modified. This is a
synthetic testing identity, not authorization to approve real contracts,
grants, funding, or procurement.

## Preflight and provision

Use the clean HTTPS worktree after this change has been merged. The owner
must retain the isolated identity administrator credential securely and
have a unique generated 32–128 character printable ASCII password in a
local password manager for the new user. Never paste either in a ticket,
chat, terminal command, Git, or a screenshot.

```powershell
Set-Location "$HOME\Downloads\BEAD_IT-KIRI-TLS"
.\scripts\provision-kiri-approver.ps1 -InspectProfile
```

The read-only inspection reports whether the Keycloak user profile manages the
two security attributes and whether existing user details expose them. If they
are missing, first reconcile the stored synthetic attribute values with the
owner's existing read-only identity database evidence. In the isolated realm,
owner approval is required for the following targeted schema update:

```powershell
.\scripts\provision-kiri-approver.ps1 -ConfigureProfile
```

This adds only absent `tenant_id` and `actor_type` managed definitions (admin-only
view/edit, single-valued, options restricted to the two synthetic tenants and
human actor). It retains existing profile attributes, groups and settings;
unmanaged attributes must remain disabled. Conflicting definitions, an
unexpected unmanaged-attribute policy, or an existing approver cause a stop.
It checks for concurrent profile edits, reads the result back and verifies the
two original synthetic accounts' exact attributes; it does not create or modify
a user or enable grants. If readback is ambiguous, stop and review the profile
privately before proceeding. No database updates or realm re-import are used.
For a fresh deployment, use the same inspection and explicit configuration
step; the initial realm import does not configure these managed definitions.

Only after successful profile verification, provision the account:

```powershell
.\scripts\provision-kiri-approver.ps1
```

The wrapper checks the Docker context target's Compose project/service,
running state, and absence of published Keycloak ports. A one-shot Python
container shares only the existing identity container's network namespace,
using loopback HTTP to the private Keycloak server. It uses the existing
master admin-cli credential flow; it never enables password grants for the
pilot browser client or exposes an administration endpoint. The password
and administrator secret are provided through stdin, not container
environment, command arguments, or files; the password is prompted with
echo disabled. The helper does not print tokens or response bodies.

The helper checks both existing pilot identities and the non-composite
approver role, refuses any account with the proposed username, creates
the user disabled, verifies its exact tenant/actor attributes, assigns
only the approver application role, checks effective realm roles and
realm-management client roles and group membership, sets the password,
and only then enables the account. Keycloak's built-in default realm
roles may remain. The short-lived administrative session is logged out.
If any check fails, do not rerun blindly: newly created user is disabled
when its identity can be verified and the admin connection is working;
otherwise inspect privately. Existing accounts are never changed.

Keycloak 26.4.7 REST and CLI reference:
- https://www.keycloak.org/docs-api/26.4.7/rest-api/
- https://www.keycloak.org/docs/26.4.7/server_admin/index.html

## Browser acceptance

1. As existing pilot-2 (program_manager), open a pending synthetic
   recommendation, submit a decision and confirm HTTP 403 in developer
   tools. Reload and verify status stays pending.
2. Switch accounts using the existing HTTPS browser workflow. Sign in
   as pilot-2-approver. Confirm identity tenant above, approver role,
   and that the create-project control is unavailable. Verify Pilot-2's
   existing project is listed, not Pilot-1's projects.
3. Select Pilot-2's existing project and load recommendations. Inspect
   evidence, proposer, model version and rationale. Test a synthetic
   decision on one specific pending recommendation. Reject a
   recommendation that lacks required evidence, or approve only an
   appropriate synthetic advisory recommendation for evidence collection.
   Record a meaningful review rationale. No external action is executed.
4. Confirm HTTP 200, reload, and verify reviewed_by, reviewed_at and
   decision rationale are set, with reviewer distinct from proposed_by.
   Repeat the exact decision request once and expect HTTP 409; do not
   create additional recommendations just to repeat a decision.
5. Verify the corresponding recommendation decision audit event using
   the existing owner-authorized read-only database evidence workflow.
   Confirm no cross-tenant access and sign out.

Record only sanitized outcomes. If a gate fails, stop and review. Retain
the approver solely for owner-authorized synthetic testing. For retirement
or suspected exposure, use an owner-authorized private administrative
session to revoke sessions and disable this exact account; do not remove
the audit trail or reset the database. This procedure does not mark
production release approved or make the application public.
