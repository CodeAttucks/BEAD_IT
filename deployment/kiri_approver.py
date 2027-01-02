"""Owner-operated, loopback-only Keycloak synthetic approver provisioning.

Run via scripts/provision-kiri-approver.ps1. No secrets in arguments or logs.
"""
import copy
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE = "http://127.0.0.1:8080"
REALM = "/admin/realms/beadit"
TOKEN = "/realms/master/protocol/openid-connect/token"
LOGOUT = "/realms/master/protocol/openid-connect/logout"
USERNAME = "pilot-2-approver"
TENANT1 = "11111111-1111-4111-8111-111111111111"
TENANT2 = "22222222-2222-4222-8222-222222222222"
ALLOWED = {"approver", "default-roles-beadit", "offline_access", "uma_authorization"}


class ProvisionError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ProvisionError(message)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Admin:
    def __init__(self):
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect()
        )
        self.token = None
        self.refresh = None

    def request(self, method, path, expected, data=None, form=False, authenticated=True):
        require(path.startswith("/") and not path.startswith("//"), "Invalid internal path")
        headers = {"Accept": "application/json"}
        payload = None
        if data is not None:
            if form:
                headers["Content-Type"] = "application/x-www-form-urlencoded"
                payload = urllib.parse.urlencode(data).encode()
            else:
                headers["Content-Type"] = "application/json"
                payload = json.dumps(data).encode()
        if authenticated:
            require(self.token, "Missing administrative session")
            headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(BASE + path, data=payload, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=12) as res:
                require(res.status == expected, f"Unexpected HTTP {res.status}")
                raw = res.read(2_000_001)
                require(len(raw) <= 2_000_000, "Oversized administrative response")
                obj = json.loads(raw) if raw else None
                return obj, res.headers.get("Location")
        except urllib.error.HTTPError as exc:
            raise ProvisionError(f"Internal administrative HTTP {exc.code}") from None
        except (OSError, ValueError):
            raise ProvisionError("Internal administrative connection or response failed") from None

    def login(self, password):
        data, _ = self.request("POST", TOKEN, 200, {
            "client_id": "admin-cli", "grant_type": "password",
            "username": "pilot-admin", "password": password,
        }, form=True, authenticated=False)
        require(isinstance(data, dict) and isinstance(data.get("access_token"), str)
                and isinstance(data.get("refresh_token"), str),
                "Administrative access and logout credentials not returned")
        self.token, self.refresh = data["access_token"], data["refresh_token"]

    def logout(self):
        if isinstance(self.refresh, str):
            self.request("POST", LOGOUT, 204, {
                "client_id": "admin-cli", "refresh_token": self.refresh,
            }, form=True, authenticated=False)
        self.token = self.refresh = None

    def get(self, path):
        obj, _ = self.request("GET", path, 200)
        return obj

    def change(self, method, path, expected, data=None):
        _, location = self.request(method, path, expected, data)
        return location


def exact_users(api, username):
    path = REALM + "/users?" + urllib.parse.urlencode({"username": username, "exact": "true", "briefRepresentation": "false"})
    users = api.get(path)
    require(isinstance(users, list) and all(u.get("username") == username for u in users),
            "Exact user lookup did not match")
    return users


def verify_tenant(user, tenant):
    attrs = user.get("attributes", {})
    require(attrs.get("tenant_id") == [tenant] and attrs.get("actor_type") == ["human"],
            "Unexpected user tenant or actor attributes")


PROFILE = REALM + "/users/profile"
REQUIRED_ATTRIBUTES = {
    "tenant_id": {"name": "tenant_id", "displayName": "Tenant ID", "multivalued": False,
                  "permissions": {"view": ["admin"], "edit": ["admin"]},
                  "validations": {"options": {"options": [TENANT1, TENANT2]}}},
    "actor_type": {"name": "actor_type", "displayName": "Actor type", "multivalued": False,
                   "permissions": {"view": ["admin"], "edit": ["admin"]},
                   "validations": {"options": {"options": ["human"]}}},
}


def check_realm(api):
    realm = api.get(REALM)
    require(realm.get("realm") == "beadit" and realm.get("registrationAllowed") is False,
            "Unexpected realm configuration")


def pilot_users(api, tolerate_missing=False):
    for name, tenant in (("pilot-1", TENANT1), ("pilot-2", TENANT2)):
        users = exact_users(api, name)
        require(len(users) == 1, "Expected existing synthetic pilot account not found")
        user_id = str(uuid.UUID(users[0]["id"]))
        user = api.get(REALM + "/users/" + user_id)
        require(user.get("id") == user_id and user.get("username") == name
                and user.get("enabled") is True, "Unexpected existing user identity or state")
        attrs = user.get("attributes") or {}
        if tolerate_missing:
            # Missing API attributes may be filtered by the user profile. A
            # present but incorrect value is never tolerated or rewritten.
            for key, value in (("tenant_id", [tenant]), ("actor_type", ["human"])):
                require(key not in attrs or attrs[key] == value,
                        "Existing user has a conflicting attribute")
        else:
            verify_tenant(user, tenant)
        print(f"PASS: {name} account identity verified; administrative attributes visible: "
              f"{all(key in attrs for key in REQUIRED_ATTRIBUTES)}", flush=True)


def profile_update(profile):
    require(isinstance(profile, dict) and profile.get("unmanagedAttributePolicy") in (None, "DISABLED"),
            "Unexpected unmanaged attribute policy; review manually")
    attrs = profile.get("attributes")
    require(isinstance(attrs, list) and all(isinstance(a, dict) and isinstance(a.get("name"), str) for a in attrs),
            "Unexpected user profile schema")
    names = [a["name"] for a in attrs]
    require(len(names) == len(set(names)), "Duplicate user profile attribute definitions")
    result = copy.deepcopy(profile)
    for key, required in REQUIRED_ATTRIBUTES.items():
        if key not in names:
            result["attributes"].append(copy.deepcopy(required))
            continue
        old = attrs[names.index(key)]
        require(old.get("permissions") == required["permissions"]
                and old.get("multivalued") in (None, False)
                and old.get("validations", {}).get("options") == required["validations"]["options"],
                "Existing security attribute definition conflicts; review manually")
    return result


def profile_mode(api, apply):
    check_realm(api)
    before = api.get(PROFILE)
    after = profile_update(before)
    names = {a["name"] for a in before["attributes"]}
    for key in REQUIRED_ATTRIBUTES:
        print(f"Profile attribute {key}: {'managed' if key in names else 'not managed'}")
    print("Unmanaged attribute policy: DISABLED (explicit or default)")
    pilot_users(api, tolerate_missing=True)
    require(not exact_users(api, USERNAME), "Approver already exists; inspect privately before any profile change")
    if not apply:
        print("READ-ONLY PROFILE INSPECTION COMPLETED; no changes made")
        return
    if before != after:
        # Refuse a concurrent profile change and preserve every unrelated
        # setting, existing attribute and group.
        require(api.get(PROFILE) == before, "User profile changed during inspection")
        api.change("PUT", PROFILE, 200, after)
        print("PASS: Targeted managed attributes submitted")
    verified = api.get(PROFILE)
    require(profile_update(verified) == verified, "Managed attribute readback failed")
    old_other = copy.deepcopy(before)
    new_other = copy.deepcopy(verified)
    for obj in (old_other, new_other):
        obj["attributes"] = [a for a in obj["attributes"] if a["name"] not in REQUIRED_ATTRIBUTES]
        if obj.get("unmanagedAttributePolicy") in (None, "DISABLED"):
            obj["unmanagedAttributePolicy"] = "DISABLED"
    require(old_other == new_other, "Unrelated profile settings changed; inspect before proceeding")
    pilot_users(api)
    print("PASS: Managed identity attributes and existing tenant values verified; no account created")


def provision(api, password):
    check_realm(api)
    profile = api.get(PROFILE)
    require(profile_update(profile) == profile, "Managed security attributes missing; inspect/configure profile first")
    pilot_users(api)
    require(not exact_users(api, USERNAME), "Approver already exists; no changes performed")
    role = api.get(REALM + "/roles/approver")
    require(role.get("name") == "approver" and isinstance(role.get("id"), str)
            and role.get("composite") is False and role.get("clientRole") is False,
            "Approver role is not the expected non-composite realm role")
    clients = api.get(REALM + "/clients?clientId=realm-management")
    require(isinstance(clients, list) and len(clients) == 1
            and clients[0].get("clientId") == "realm-management",
            "Cannot verify realm administration role boundary")
    management = str(uuid.UUID(clients[0]["id"]))
    print("PASS: Exact realm, two tenant identities, and approver role validated", flush=True)

    # Do not act on an existing user or enable a partially configured account.
    new_path = None
    try:
        location = api.change("POST", REALM + "/users", 201, {
            "username": USERNAME, "enabled": False,
            "firstName": "Synthetic", "lastName": "Tenant 2 Approver",
            "email": USERNAME + "@example.invalid", "emailVerified": True,
            "attributes": {"tenant_id": [TENANT2], "actor_type": ["human"]},
        })
        path = urllib.parse.urlsplit(location or "").path
        match = re.fullmatch(re.escape(REALM) + r"/users/([0-9a-fA-F-]{36})", path)
        require(match, "Created disabled account location unknown; inspect before retrying")
        new_id = str(uuid.UUID(match.group(1)))
        new_path = REALM + "/users/" + new_id
        user = api.get(new_path)
        require(user.get("username") == USERNAME and user.get("enabled") is False,
                "New account identity/state unexpected")
        verify_tenant(user, TENANT2)

        api.change("POST", new_path + "/role-mappings/realm", 204, [
            {"id": role["id"], "name": role["name"]}
        ])
        roles = api.get(new_path + "/role-mappings/realm/composite")
        names = {r["name"] for r in roles}
        require("approver" in names and names <= ALLOWED, "Unexpected effective realm roles")
        require(api.get(new_path + "/groups") == [], "New user has unexpected group memberships")
        require(api.get(new_path + "/role-mappings/clients/" + management + "/composite") == [],
                "New user has realm management roles")
        api.change("PUT", new_path + "/reset-password", 204, {
            "type": "password", "value": password, "temporary": False,
        })
        api.change("PUT", new_path, 204, {"enabled": True})
        user = api.get(new_path)
        verify_tenant(user, TENANT2)
        require(user.get("username") == USERNAME and user.get("enabled") is True,
                "New account activation not confirmed")
        print("PASS: Independent Pilot-2 approver enabled; no realm administration roles")
    except Exception:
        if new_path:
            try:
                api.change("PUT", new_path, 204, {"enabled": False})
                print("SAFETY: Newly created account disabled; inspect before retrying")
            except Exception:
                print("STOP: Could not confirm new account disabled; inspect privately")
        else:
            print("STOP: Creation state not confirmed; inspect before retrying")
        raise


def main():
    api = Admin()
    code = 1
    try:
        credentials = json.load(sys.stdin)
        admin_password = credentials["admin_password"]
        mode = credentials.get("mode", "provision")
        require(mode in ("provision", "inspect-profile", "configure-profile"),
                "Unexpected operation mode")
        require(isinstance(admin_password, str) and len(admin_password) >= 32,
                "Administrative credential required")
        if mode == "provision":
            password = credentials["approver_password"]
            require(isinstance(password, str) and len(password) >= 32
                    and password != admin_password, "Distinct strong credentials required")
        api.login(admin_password)
        if mode == "provision":
            provision(api, password)
        else:
            profile_mode(api, apply=mode == "configure-profile")
        code = 0
    except ProvisionError as exc:
        print("STOP:", str(exc))
    except Exception:
        print("STOP: Unexpected provisioning failure; inspect privately before retrying")
    finally:
        try:
            api.logout()
        except Exception:
            print("STOP: Administrative session logout not confirmed")
            code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
