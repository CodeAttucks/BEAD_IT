"""Build a local-only Keycloak realm from runtime-generated credentials."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

TENANTS = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222")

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
    if len(passwords) != 2 or any(len(p) < 32 for p in passwords) or passwords[0] == passwords[1]:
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
                       "realmRoles":["program_manager"], "credentials":[{"type":"password","value":passwords[i],"temporary":False}]}
                      for i, tenant in enumerate(TENANTS)]}

def main():
    target = Path("/realm/beadit-realm.json")
    target.write_text(json.dumps(realm([os.environ["PILOT_USER1_PASSWORD"], os.environ["PILOT_USER2_PASSWORD"]], os.getenv("PILOT_PUBLIC_ORIGIN", "http://localhost:3000"))), encoding="utf-8")

if __name__ == "__main__":
    main()
