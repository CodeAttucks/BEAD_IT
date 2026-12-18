# BEAD_IT MVP final gate
Baseline: PR41 merged e812551b120849e4806b6d346391edc32c65d629; CI, DevSecOps and CodeQL passed.
After PR42 and PR43 merge, record exact integrated SHA and workflow links. Require all mandatory tests, frontend build, authenticated gateway fixture and recovery drill to pass. Do not promote main automatically.
## Local acceptance
Preserve existing Kiri volumes and original .env.pilot. Back up keys independently of database backups. Record pre/post record counts. Rebuild in the existing Compose project only after owner approval; never use down -v. Verify browser sign-in, financial scenario, independent approval/rejection, CRM lifecycle, GIS, export, worker persistence, session expiry/logout and two actual tenant identities/projects. Existing realm import does not update an already provisioned realm; use authorized administration to establish missing test identities, without overwriting existing users.
## Evidence and disposition
Record PASS/FAIL/BLOCKED/NOT RUN, timestamp, tester, candidate SHA and redacted evidence for each gate. Verify new encrypted records and legacy compatibility, operational key recovery, backup restore integrity and measured RTO/RPO. No real customer data. Agent category checks do not prove domain accuracy. Require independent reviewer benchmark before claiming accuracy.
Final security acceptance remains HOLD pending explicit owner/security signoff. Investor demo is synthetic and local; no production authorization or FedRAMP authorization implied. No additional paid infrastructure or public exposure.
