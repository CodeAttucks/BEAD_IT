"""Owner-operated, loopback-only Keycloak synthetic approver provisioning.

Run via scripts/provision-kiri-approver.ps1. No secrets in arguments or logs.
"""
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
    path = REALM + "/users?" + urllib.parse.urlencode({"username": username, "exact": "true"})
    users = api.get(path)
    require(isinstance(users, list) and all(u.get("username") == username for u in users),
            "Exact user lookup did not match")
    return users


def verify_tenant(user, tenant):
    attrs = user.get("attributes", {})
    require(attrs.get("tenant_id") == [tenant] and attrs.get("actor_type") == ["human"],
            "Unexpected user tenant or actor attributes")


def provision(api, password):
    realm = api.get(REALM)
    require(realm.get("realm") == "beadit" and realm.get("registrationAllowed") is False,
            "Unexpected realm configuration")
    for name, tenant in (("pilot-1", TENANT1), ("pilot-2", TENANT2)):
        users = exact_users(api, name)
        require(len(users) == 1 and users[0].get("enabled") is True,
                "Expected existing synthetic pilot account not found")
        verify_tenant(users[0], tenant)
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
        password = credentials["approver_password"]
        require(isinstance(admin_password, str) and len(admin_password) >= 32
                and isinstance(password, str) and len(password) >= 32
                and password != admin_password, "Distinct strong credentials required")
        api.login(admin_password)
        provision(api, password)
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
