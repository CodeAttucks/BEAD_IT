"""In-memory provisioning contract tests; no Keycloak connection."""
import contextlib
import io
import unittest
from deployment import kiri_approver as p

ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
ROLE = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
CLIENT = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
NEW = p.REALM + "/users/" + ID


class Fake:
    def __init__(self, *, existing=False, bad_roles=False, admin_roles=False,
                 bad_tenant=False):
        self.existing = existing
        self.bad_roles = bad_roles
        self.admin_roles = admin_roles
        self.bad_tenant = bad_tenant
        self.user = None
        self.changes = []

    @staticmethod
    def user_for(username, tenant):
        return {"username": username, "enabled": True,
                "attributes": {"tenant_id": [tenant], "actor_type": ["human"]}}

    def get(self, path):
        if path == p.REALM:
            return {"realm": "beadit", "registrationAllowed": False}
        if path.startswith(p.REALM + "/users?"):
            if "username=pilot-1&" in path:
                return [self.user_for("pilot-1", p.TENANT1)]
            if "username=pilot-2&" in path:
                return [self.user_for("pilot-2", p.TENANT1 if self.bad_tenant else p.TENANT2)]
            if "username=pilot-2-approver&" in path:
                return [self.user_for(p.USERNAME, p.TENANT2)] if self.existing else []
        if path == p.REALM + "/roles/approver":
            return {"name": "approver", "id": ROLE, "composite": False, "clientRole": False}
        if path == p.REALM + "/clients?clientId=realm-management":
            return [{"clientId": "realm-management", "id": CLIENT}]
        if path == NEW:
            return self.user.copy()
        if path == NEW + "/role-mappings/realm/composite":
            return [{"name": "approver"}, {"name": "default-roles-beadit"},
                    {"name": "tenant_admin" if self.bad_roles else "uma_authorization"}]
        if path == NEW + "/groups":
            return []
        if path == NEW + "/role-mappings/clients/" + CLIENT + "/composite":
            return [{"name": "realm-admin"}] if self.admin_roles else []
        raise AssertionError(path)

    def change(self, method, path, expected, data=None):
        self.changes.append((method, path, data))
        if path == p.REALM + "/users":
            self.user = data.copy()
            return "https://example.invalid" + NEW
        if path == NEW:
            self.user.update(data)


class ProvisionTests(unittest.TestCase):
    def run_provision(self, api):
        with contextlib.redirect_stdout(io.StringIO()):
            p.provision(api, "x" * 32)

    def test_disabled_until_verified_and_only_approver_granted(self):
        api = Fake()
        self.run_provision(api)
        self.assertEqual([c[1] for c in api.changes], [
            p.REALM + "/users", NEW + "/role-mappings/realm",
            NEW + "/reset-password", NEW])
        self.assertFalse(api.changes[0][2]["enabled"])
        self.assertEqual(api.changes[1][2], [{"id": ROLE, "name": "approver"}])
        self.assertEqual(api.changes[-1][2], {"enabled": True})
        self.assertEqual(api.user["attributes"], {"tenant_id": [p.TENANT2], "actor_type": ["human"]})

    def test_existing_user_never_modified(self):
        api = Fake(existing=True)
        with self.assertRaises(p.ProvisionError):
            self.run_provision(api)
        self.assertEqual(api.changes, [])

    def test_wrong_tenant_never_modified(self):
        api = Fake(bad_tenant=True)
        with self.assertRaises(p.ProvisionError):
            self.run_provision(api)
        self.assertEqual(api.changes, [])

    def test_excessive_realm_roles_leave_account_disabled(self):
        api = Fake(bad_roles=True)
        with self.assertRaises(p.ProvisionError):
            self.run_provision(api)
        self.assertEqual(api.changes[-1][2], {"enabled": False})
        self.assertFalse(api.user["enabled"])
        self.assertFalse(any(c[1].endswith("reset-password") for c in api.changes))

    def test_client_admin_roles_leave_account_disabled(self):
        api = Fake(admin_roles=True)
        with self.assertRaises(p.ProvisionError):
            self.run_provision(api)
        self.assertFalse(api.user["enabled"])


if __name__ == "__main__":
    unittest.main()
