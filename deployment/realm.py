"""Build a local-only Keycloak realm from runtime-generated credentials."""
import base64
import hashlib
import json
import os
import secrets
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

TENANTS = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222")

HASH_ITERATIONS = 600_000


def password_credential(password):
    # Keycloak imports a serialized PasswordCredentialModel. Use a separate
    # unpredictable salt for each generated printable ASCII pilot credential.
    salt = secrets.token_bytes(16)
    verifier = hashlib.pbkdf2_hmac("sha256", password.encode("ascii"), salt,
                                  HASH_ITERATIONS, dklen=32)
    return {
        "type": "password",
        "credentialData": json.dumps({"hashIterations": HASH_ITERATIONS,
                                      "algorithm": "pbkdf2-sha256",
                                      "additionalParameters": {}}),
        "secretData": json.dumps({"value": base64.b64encode(verifier).decode("ascii"),
                                  "salt": base64.b64encode(salt).decode("ascii"),
                                  "additionalParameters": {}}),
    }


def realm(passwords, origin="http://localhost:3000"):
    # The browser and server must use one exact registered public origin.
    parsed = urlsplit(origin)
    if origin != "http://localhost:3000":
        port = parsed.port
        expected = f"https://{parsed.hostname}" + (":9443" if port == 9443 else "")
        if (
            parsed.scheme != "https" or not parsed.hostname or "." not in parsed.hostname
            or port not in (None, 9443) or parsed.username is not None or parsed.password is not None
            or origin != expected
        ):
            raise ValueError("An exact HTTPS pilot origin is required")
    redirect = origin + "/pilot"
    if (len(passwords) != 2 or any(
            not isinstance(p, str) or not 32 <= len(p) <= 128 or
            not all(33 <= ord(c) <= 126 for c in p) for p in passwords
        ) or passwords[0] == passwords[1]):
        raise ValueError("Distinct generated pilot passwords required")
    def mapper(name, attribute):
        return {"name": name, "protocol": "openid-connect", "protocolMapper": "oidc-usermodel-attribute-mapper",
                "config": {"user.attribute": attribute, "claim.name": attribute, "jsonType.label": "String",
                           "access.token.claim": "true", "id.token.claim": "false"}}
    return {"realm": "beadit", "enabled": True, "registrationAllowed": False,
            "accessTokenLifespan": 300, "roles": {"realm": [{"name": r} for r in ("viewer","program_manager","tenant_admin","approver")]},
            "clients": [{"clientId": "beadit-pilot", "enabled": True, "publicClient": True,
                         "standardFlowEnabled": True, "directAccessGrantsEnabled": False,
                         "implicitFlowEnabled": False, "redirectUris": [redirect],
                         "webOrigins": [origin],
                         "attributes": {"pkce.code.challenge.method": "S256", "post.logout.redirect.uris": redirect},
                         "protocolMappers": [mapper("tenant", "tenant_id"), mapper("actor", "actor_type"),
                            {"name":"api audience","protocol":"openid-connect","protocolMapper":"oidc-audience-mapper",
                             "config":{"included.custom.audience":"beadit-api","access.token.claim":"true","id.token.claim":"false"}}]}],
            "users": [{"username": f"pilot-{i+1}", "enabled": True, "emailVerified": True,
                       "firstName":"Synthetic","lastName":f"Tenant {i+1}","email":f"pilot-{i+1}@example.invalid",
                       "attributes":{"tenant_id":[tenant],"actor_type":["human"]},
                       "realmRoles":["program_manager"], "credentials":[password_credential(passwords[i])]}
                      for i, tenant in enumerate(TENANTS)]}

def write_realm(target, passwords, origin="http://localhost:3000"):
    # Never serialize raw passwords. Atomically replace the previous import in
    # the restricted volume; temporary and final files are created owner-only.
    config = realm(passwords, origin)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=target.parent, prefix=".realm-",
                                         delete=False) as output:
            temporary = Path(output.name)
            json.dump(config, output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    write_realm(Path("/realm/beadit-realm.json"),
                [os.environ["PILOT_USER1_PASSWORD"], os.environ["PILOT_USER2_PASSWORD"]],
                os.getenv("PILOT_PUBLIC_ORIGIN", "http://localhost:3000"))

if __name__ == "__main__":
    main()
