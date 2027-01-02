"""In-memory provisioning contract tests; no Keycloak connection."""
import contextlib
import copy
import io
import unittest
from deployment import kiri_approver as p

ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
ROLE = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
CLIENT = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
NEW = p.REALM + "/users/" + ID
P1 = "11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
P2 = "22222222-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


class Fake:
    def __init__(self, *, existing=False, bad_roles=False, admin_roles=False,
                 bad_tenant=False, profile_missing=False):
        self.existing = existing
        self.bad_roles = bad_roles
        self.admin_roles = admin_roles
        self.bad_tenant = bad_tenant
        self.user = None
        self.changes = []
        self.profile = {"unmanagedAttributePolicy": "DISABLED", "attributes": [{"name": "username"}], "groups": []}
        if not profile_missing:
            self.profile = p.profile_update(self.profile)

    @staticmethod
    def user_for(username, tenant):
        return {"id": P1 if username == "pilot-1" else P2, "username": username, "enabled": True,
                "attributes": {"tenant_id": [tenant], "actor_type": ["human"]}}

    def get(self, path):
        if path == p.REALM:
            return {"realm": "beadit", "registrationAllowed": False}
        if path == p.PROFILE:
            return copy.deepcopy(self.profile)
        if path in (p.REALM + "/users/" + P1, p.REALM + "/users/" + P2):
            result = self.user_for("pilot-1", p.TENANT1) if path.endswith(P1) else self.user_for("pilot-2", p.TENANT1 if self.bad_tenant else p.TENANT2)
            if not any(a["name"] == "tenant_id" for a in self.profile["attributes"]):
                result.pop("attributes", None)
            return result
        if path.startswith(p.REALM + "/users?"):
            if "username=pilot-1&" in path:
                return [{"id": P1, "username": "pilot-1"}]
            if "username=pilot-2&" in path:
                return [{"id": P2, "username": "pilot-2"}]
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
        if path == p.PROFILE:
            self.profile = copy.deepcopy(data)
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


    def test_provision_refuses_unmanaged_security_attributes(self):
        api = Fake(profile_missing=True)
        with self.assertRaises(p.ProvisionError):
            self.run_provision(api)
        self.assertEqual(api.changes, [])

    def test_inspection_does_not_modify_profile_or_users(self):
        api = Fake(profile_missing=True)
        with contextlib.redirect_stdout(io.StringIO()):
            p.profile_mode(api, apply=False)
        self.assertEqual(api.changes, [])

    def test_managed_profile_preserves_other_settings_and_only_admin_can_edit(self):
        api = Fake(profile_missing=True)
        original = copy.deepcopy(api.profile)
        with contextlib.redirect_stdout(io.StringIO()):
            p.profile_mode(api, apply=True)
        self.assertEqual(len(api.changes), 1)
        self.assertEqual(api.changes[0][:2], ("PUT", p.PROFILE))
        self.assertEqual(api.profile["attributes"][0], original["attributes"][0])
        self.assertEqual(api.profile["groups"], original["groups"])
        self.assertEqual(api.profile["unmanagedAttributePolicy"], "DISABLED")
        for attr in api.profile["attributes"][1:]:
            self.assertEqual(attr["permissions"], {"view": ["admin"], "edit": ["admin"]})
            self.assertFalse(attr["multivalued"])
        self.assertIsNone(api.user)

    def test_conflicting_profile_or_unmanaged_policy_refused(self):
        for change in ("policy", "permissions"):
            api = Fake()
            if change == "policy":
                api.profile["unmanagedAttributePolicy"] = "ENABLED"
            else:
                api.profile["attributes"][1]["permissions"]["edit"] = ["user"]
            with self.subTest(change=change), self.assertRaises(p.ProvisionError):
                p.profile_mode(api, apply=True)
            self.assertEqual(api.changes, [])

    def test_configure_is_idempotent_and_refuses_existing_approver(self):
        api = Fake()
        with contextlib.redirect_stdout(io.StringIO()):
            p.profile_mode(api, apply=True)
        self.assertEqual(api.changes, [])
        api = Fake(existing=True, profile_missing=True)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(p.ProvisionError):
            p.profile_mode(api, apply=True)
        self.assertEqual(api.changes, [])

if __name__ == "__main__":
    unittest.main()
