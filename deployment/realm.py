"""Build a local-only Keycloak realm from runtime-generated credentials."""
import json
import os
from pathlib import Path

TENANTS = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222")

def realm(passwords):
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
                         "implicitFlowEnabled": False, "redirectUris": ["http://localhost:3000/pilot"],
                         "webOrigins": ["http://localhost:3000"],
                         "attributes": {"pkce.code.challenge.method": "S256", "post.logout.redirect.uris": "http://localhost:3000/pilot"},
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
    target.write_text(json.dumps(realm([os.environ["PILOT_USER1_PASSWORD"], os.environ["PILOT_USER2_PASSWORD"]])), encoding="utf-8")

if __name__ == "__main__":
    main()
