"""Static configuration contracts; actual Docker and CA acceptance are separate."""
import unittest
from pathlib import Path

from deployment.realm import realm

ROOT = Path(__file__).resolve().parents[1]
HOST = "beadit-pilot-example.duckdns.org"
ORIGIN = f"https://{HOST}:9443"
PASSWORDS = ["A" * 40, "B" * 40]


class TrustedTLSContract(unittest.TestCase):
    def source(self, path):
        return (ROOT / path).read_text(encoding="utf-8")

    def test_exact_https_realm_registration(self):
        client = realm(PASSWORDS, ORIGIN)["clients"][0]
        self.assertEqual(client["redirectUris"], [ORIGIN + "/pilot"])
        self.assertEqual(client["webOrigins"], [ORIGIN])
        self.assertEqual(client["attributes"]["post.logout.redirect.uris"], ORIGIN + "/pilot")
        self.assertEqual(client["attributes"]["pkce.code.challenge.method"], "S256")
        self.assertFalse(client["directAccessGrantsEnabled"])
        self.assertFalse(client["implicitFlowEnabled"])

    def test_reject_invalid_public_origin(self):
        for origin in ("http://example.invalid", ORIGIN + "/", ORIGIN + "/pilot",
                       ORIGIN + "?redirect=x", ORIGIN + "#x",
                       "https://user@example.invalid", f"https://{HOST}:8443",
                       f"https://{HOST}:443", f"https://{HOST}:09443"):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                realm(PASSWORDS, origin)

    def test_standard_https_origin_preserved(self):
        origin = f"https://{HOST}"
        client = realm(PASSWORDS, origin)["clients"][0]
        self.assertEqual(client["redirectUris"], [origin + "/pilot"])
        self.assertEqual(client["webOrigins"], [origin])

    def test_local_registration_preserved(self):
        client = realm(PASSWORDS)["clients"][0]
        self.assertEqual(client["redirectUris"], ["http://localhost:3000/pilot"])
        self.assertEqual(client["attributes"]["post.logout.redirect.uris"], "http://localhost:3000/pilot")
        self.assertIn("https://localhost:6443/realms/beadit", self.source("app/pilot/oidc.ts"))

    def test_standalone_loopback_and_private_networks(self):
        compose = self.source("compose.kiri-tls.yaml")
        self.assertIn("name: beadit-kiri-tls", compose)
        self.assertEqual(compose.count("    ports:"), 1)
        self.assertIn('"127.0.0.1:9443:9443/tcp"', compose)
        self.assertNotIn("8443", compose)
        self.assertNotIn("pilot-db:", compose)
        self.assertIn("KC_DB_USERNAME: keycloak_app", compose)
        self.assertIn("KC_PROXY_TRUSTED_ADDRESSES: 172.30.90.2/32", compose)
        self.assertIn("ipv4_address: 172.30.90.2", compose)
        self.assertIn("KC_HOSTNAME_STRICT: \"true\"", compose)
        self.assertIn("OIDC_ISSUER: https://", compose)
        self.assertEqual(compose.count(":9443"), 6)
        self.assertNotIn("127.0.0.1:443:", compose)
        self.assertIn("OIDC_JWKS_URL: http://identity:8080", compose)
        self.assertIn("internal: true", compose)
        self.assertIn("public-tls:/certs:ro", compose)
        self.assertNotIn("beadit-kiri-acme", compose)

    def test_database_health_checks_require_tcp(self):
        # Fresh PostGIS containers can accept socket connections before TCP.
        compose = self.source("compose.kiri-tls.yaml")
        for service, database in (("db", "beadit"), ("identity-db", "keycloak")):
            with self.subTest(service=service):
                # Limit each assertion to its own service definition.
                block = compose.split(f"\n  {service}:\n", 1)[1].split("\n\n", 1)[0]
                self.assertIn(f'test: ["CMD", "pg_isready", "-h", "127.0.0.1", "-p", "5432", "-U", "postgres", "-d", "{database}"]', block)
                self.assertNotIn("pg_isready -U", block)

    def test_proxy_limits_identity_and_frontend_paths(self):
        proxy = self.source("infra/kiri-tls/Caddyfile")
        self.assertIn("auto_https off", proxy)
        self.assertIn("tls /certs/fullchain.pem /certs/privkey.pem", proxy)
        self.assertIn("@identity path /realms/beadit /realms/beadit/* /resources/*", proxy)
        self.assertIn("@dashboard path /pilot /pilot/ /api/pilot-session /_next/static/* /favicon.ico", proxy)
        self.assertIn("respond 404", proxy)
        self.assertIn("header_up X-Forwarded-Proto https", proxy)
        self.assertIn("https://{$PILOT_PUBLIC_HOST}:9443", proxy)
        self.assertIn("header_up X-Forwarded-Host {$PILOT_PUBLIC_HOST}:9443", proxy)
        self.assertIn("header_up X-Forwarded-Port 9443", proxy)
        self.assertNotIn("tls internal", proxy)
        self.assertNotIn("tls_insecure_skip_verify", proxy)

    def test_browser_and_gateway_share_origin(self):
        oidc = self.source("app/pilot/oidc.ts")
        route = self.source("app/api/pilot-session/route.ts")
        self.assertIn("pilotOrigin", oidc)
        self.assertIn('pilotOrigin+"/realms/beadit"', oidc)
        self.assertIn('const redirect=pilotOrigin+"/pilot"', oidc)
        self.assertEqual(oidc.count("location.origin!==pilotOrigin"), 3)
        self.assertIn("pilotOrigin as origin", route)
        self.assertIn('req.headers.get("origin")!==origin', route)
        self.assertIn('req.headers.get("host")!==host', route)
        self.assertIn('origin.startsWith("https://")||', route)
        self.assertIn('redirect_uri:origin+"/pilot"', route)

    def test_sensitive_build_context_excluded(self):
        ignored = self.source(".dockerignore")
        for pattern in (".local", "**/.local", "**/*.dump", "**/*.pgdump",
                        "**/*.keystore", "**/BEAD_IT-Secure-Backups"):
            self.assertIn(pattern, ignored.splitlines())


if __name__ == "__main__":
    unittest.main()
