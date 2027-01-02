"""Read-only checks on fresh restore targets; never print records or secrets."""
import json
import os
import sys
import urllib.request
from pathlib import Path

TENANTS = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222")
TABLES = (
    "projects", "grant_records", "commercial_records", "recommendations", "audit_events",
    "agent_tasks", "portfolios", "programs", "work_items", "schedule_dependencies",
    "budget_records", "change_requests", "raid_items", "contractors",
    "contractor_performance", "contractor_invoices", "executive_escalations",
    "kpi_values", "spatial_assets",
)
SECRETS = Path("/recovery/secrets")


def env():
    result = {}
    for line in (SECRETS / "deployment.env").read_text().splitlines():
        name, value = line.split("=", 1)
        result[name] = value[1:-1] if value.startswith("'") and value.endswith("'") else value
    return result


def application():
    import psycopg
    from psycopg import sql
    from bead_api.protected_payload import decode_payload
    from fastapi import HTTPException

    values = env()
    for key in ("PILOT_FIELD_KEYS", "PILOT_FIELD_KEY_VERSION"):
        os.environ[key] = values[key]

    def connect(user, key):
        return psycopg.connect(host="127.0.0.1", dbname="beadit", user=user,
                               password=values[key], connect_timeout=5,
                               options="-c default_transaction_read_only=on")

    with connect("postgres", "POSTGRES_PASSWORD") as admin:
        role = admin.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname='beadit_app'").fetchone()
        assert role == (False, False)
        rows = admin.execute("""
            SELECT relname, relrowsecurity, relforcerowsecurity, pg_get_userbyid(relowner)
            FROM pg_class JOIN pg_namespace n ON n.oid=relnamespace
            WHERE n.nspname='public' AND relname=ANY(%s)
        """, (list(TABLES),)).fetchall()
        assert len(rows) == len(TABLES)
        assert all(enabled and forced and owner != "beadit_app" for _, enabled, forced, owner in rows)
        expected = {str(t): n for t, n in admin.execute("SELECT tenant_id,count(*) FROM projects GROUP BY tenant_id")}
        assert set(expected) == set(TENANTS) and all(expected.values())
        protected = []
        for table, field in (("grant_records", "grant.payload"), ("commercial_records", "commercial.payload")):
            for tenant, record, payload in admin.execute(sql.SQL(
                "SELECT tenant_id,id,payload FROM {} WHERE payload ? 'encrypted_payload'"
            ).format(sql.Identifier(table))):
                assert isinstance(decode_payload(payload, tenant, record, field), dict)
                protected.append((payload, tenant, record, field))
        assert protected, "No stored encrypted payload to verify"
        payload, tenant, record, field = protected[0]
        other = next(t for t in TENANTS if t != str(tenant))
        try:
            decode_payload(payload, other, record, field)
            raise AssertionError("Wrong-tenant decrypt succeeded")
        except HTTPException as exc:
            assert exc.status_code == 503
        del os.environ["PILOT_FIELD_KEYS"]
        try:
            decode_payload(payload, tenant, record, field)
            raise AssertionError("Missing-key decrypt succeeded")
        except HTTPException as exc:
            assert exc.status_code == 503

    with connect("beadit_app", "APP_DB_PASSWORD") as app:
        for tenant in TENANTS:
            with app.transaction():
                app.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant,))
                assert app.execute("SELECT count(*) FROM projects").fetchone()[0] == expected[tenant]
                assert app.execute("SELECT count(*) FROM projects WHERE tenant_id<>%s", (tenant,)).fetchone()[0] == 0
    print(f"PASS: {len(TABLES)} forced RLS tables; two-tenant role isolation; {len(protected)} encrypted payloads recovered; negative decrypt checks")


def identity():
    import psycopg
    values = env()
    with psycopg.connect(host="127.0.0.1", dbname="keycloak", user="keycloak_app",
                         password=values["IDENTITY_DB_PASSWORD"], connect_timeout=5,
                         options="-c default_transaction_read_only=on") as db:
        assert db.execute("SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user").fetchone() == (False, False)
        users = db.execute("""
            SELECT u.username,u.enabled,a.value FROM user_entity u
            JOIN realm r ON r.id=u.realm_id JOIN user_attribute a ON a.user_id=u.id
            WHERE r.name='beadit' AND a.name='tenant_id'
            AND u.username IN ('pilot-1','pilot-2','pilot-2-approver')
        """).fetchall()
        assert sorted(users) == sorted((("pilot-1", True, TENANTS[0]),
                                       ("pilot-2", True, TENANTS[1]),
                                       ("pilot-2-approver", True, TENANTS[1])))
        assert db.execute("""
            SELECT count(*) FROM user_entity u JOIN realm r ON r.id=u.realm_id
            JOIN user_role_mapping m ON m.user_id=u.id JOIN keycloak_role k ON k.id=m.role_id
            WHERE r.name='beadit' AND u.username='pilot-2-approver' AND k.name='approver'
        """).fetchone()[0] == 1
    print("PASS: restored Keycloak DB login, tenant identities and independent approver role")


def certificates():
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    from datetime import datetime, timezone

    values = env()
    root = Path("/recovery/public-tls")
    cert_bytes = (root / "fullchain.pem").read_bytes()
    key_bytes = (root / "privkey.pem").read_bytes()
    cert = x509.load_pem_x509_certificate(cert_bytes)
    key = serialization.load_pem_private_key(key_bytes, password=None)
    assert values["PILOT_PUBLIC_HOST"] in cert.extensions.get_extension_for_class(
        x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
    now = datetime.now(timezone.utc)
    assert cert.not_valid_before_utc <= now < cert.not_valid_after_utc
    assert "STAGING" not in cert.issuer.rfc4514_string().upper()
    def pub(k):
        return k.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    assert pub(cert.public_key()) == pub(key.public_key())
    acme = Path("/recovery/acme")
    assert (acme / "live/beadit/fullchain.pem").read_bytes() == cert_bytes
    assert (acme / "live/beadit/privkey.pem").read_bytes() == key_bytes
    assert any((acme / "accounts").rglob("private_key.json"))
    print("PASS: restored hostname, expiry, certificate/key match, ACME lineage and account state")


def jwks():
    metadata = json.loads((SECRETS / "metadata.json").read_text())
    with urllib.request.urlopen("http://127.0.0.1:8080/realms/beadit/protocol/openid-connect/certs", timeout=5) as response:
        restored = json.load(response)
    def canonical(value):
        return sorted(value["keys"], key=lambda item: item["kid"])
    assert canonical(restored) == canonical(metadata["jwks"])
    print("PASS: restored Keycloak service and original signing JWKS")


if __name__ == "__main__":
    try:
        {"application": application, "identity": identity,
         "certificates": certificates, "jwks": jwks}[sys.argv[1]]()
    except Exception:
        print("FAIL: isolated recovery verification", file=sys.stderr)
        sys.exit(1)
