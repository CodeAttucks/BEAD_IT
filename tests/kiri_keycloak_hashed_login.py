"""CI-only real Keycloak 26.4.7 login against a fresh hashed realm import.

No live pilot, credentials, database, published non-loopback port, or direct
access grant is used. Never print login form, tokens, passwords, or raw logs.
"""
import base64
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import build_opener, HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request

from deployment.realm import TENANTS, write_realm

IMAGE = "quay.io/keycloak/keycloak:26.4.7"
CALLBACK = "http://localhost:3000/pilot"


class ValidationError(Exception):
    """Fixed diagnostic messages only; never include response or credentials."""


class LoginForm(HTMLParser):
    def __init__(self):
        super().__init__()
        self.action = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "form" and attrs.get("id") == "kc-form-login":
            self.action = attrs.get("action")


class LocalRedirect(HTTPRedirectHandler):
    def __init__(self, origin):
        self.origin = origin

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if newurl.startswith(CALLBACK + "?"):
            return None
        if f"{target.scheme}://{target.netloc}" != self.origin:
            raise ValidationError("Unexpected external redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def client(origin):
    return build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()), LocalRedirect(origin))


def authorization(origin, username, credential, expected_tenant=None):
    browser = client(origin)
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(24)
    query = urlencode({
        "client_id": "beadit-pilot", "redirect_uri": CALLBACK,
        "response_type": "code", "scope": "openid", "state": state,
        "code_challenge": b64url(hashlib.sha256(verifier.encode("ascii")).digest()),
        "code_challenge_method": "S256",
    })
    with browser.open(origin + "/realms/beadit/protocol/openid-connect/auth?" + query, timeout=10) as response:
        form = LoginForm()
        form.feed(response.read(2 * 1024 * 1024).decode("utf-8"))
    if not form.action:
        raise ValidationError("No login form")
    action = urljoin(origin, form.action)
    target = urlsplit(action)
    if f"{target.scheme}://{target.netloc}" != origin:
        raise ValidationError("Unexpected login form origin")
    request = Request(action, urlencode({"username": username, "password": credential,
                                         "credentialId": ""}).encode("ascii"), method="POST")
    code = None
    try:
        with browser.open(request, timeout=15) as response:
            # Failed login returns a form, never a successful callback.
            if expected_tenant is not None:
                raise ValidationError("Valid credentials did not produce an authorization code")
            if response.status not in (200, 401):
                raise ValidationError("Unexpected rejected-login response")
    except HTTPError as response:
        if response.code in (302, 303):
            location = response.headers.get("Location", "")
            if not location.startswith(CALLBACK + "?"):
                raise ValidationError("Unexpected callback")
            params = parse_qs(urlsplit(location).query)
            if params.get("state") != [state]:
                raise ValidationError("Unexpected callback state")
            code = params.get("code", [None])[0]
        elif expected_tenant is None and response.code in (400, 401):
            pass
        else:
            # Only preselected error indicators and the numeric status are safe.
            # Never log the login page, form action, cookies or response body.
            page = response.read(512 * 1024).decode("utf-8", errors="replace").lower()
            markers = {
                "cookie not found": "missing session cookie",
                "cookies are disabled": "cookies disabled",
                "invalid username or password": "invalid credentials",
                "invalid code": "invalid code",
                "session not active": "inactive session",
                "page has expired": "expired page",
                "https required": "HTTPS required",
                "unexpected error": "server error",
            }
            category = next((label for phrase, label in markers.items() if phrase in page), "unclassified")
            raise ValidationError(f"Login request failed (HTTP {response.code}; {category})") from None
    if expected_tenant is None:
        if code is not None:
            raise ValidationError("Wrong credential accepted")
        return
    if not code:
        raise ValidationError("Missing authorization code")
    token_request = Request(origin + "/realms/beadit/protocol/openid-connect/token",
                            urlencode({"grant_type": "authorization_code", "client_id": "beadit-pilot",
                                       "redirect_uri": CALLBACK, "code": code,
                                       "code_verifier": verifier}).encode("ascii"), method="POST")
    with browser.open(token_request, timeout=15) as response:
        token = json.load(response)["access_token"]
    # The token came from the actual disposable Keycloak's code exchange.
    # Inspect only tenant/role claims for this login regression; do not log it.
    body = token.split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    if claims.get("tenant_id") != expected_tenant:
        raise ValidationError("Imported tenant claim did not match")
    if claims.get("actor_type") != "human":
        raise ValidationError("Imported actor claim did not match")
    if "program_manager" not in claims.get("realm_access", {}).get("roles", []):
        raise ValidationError("Imported program manager role missing")
    audience = claims.get("aud", [])
    if isinstance(audience, str):
        audience = [audience]
    if "beadit-api" not in audience:
        raise ValidationError("Imported API audience missing")


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValidationError("CI-only test")
    name = "beadit-hashed-realm-ci-" + secrets.token_hex(6)
    generated = [secrets.token_hex(32), secrets.token_hex(32)]
    created = False
    with tempfile.TemporaryDirectory(prefix="beadit-hashed-realm-") as tmp:
        root = Path(tmp)
        path = root / "beadit-realm.json"
        write_realm(path, generated)
        # Only ephemeral synthetic salted verifiers are in this read-only CI mount.
        # Container UID differs from the runner; no actual deployment secret is used.
        root.chmod(0o755)
        path.chmod(0o644)
        try:
            subprocess.run(["docker", "run", "-d", "--rm", "--name", name,
                            "-p", "127.0.0.1::8080",
                            "--mount", f"type=bind,source={root},target=/opt/keycloak/data/import,readonly",
                            IMAGE, "start-dev", "--import-realm"],
                           check=True, stdout=subprocess.DEVNULL, timeout=180)
            created = True
            published = subprocess.check_output(["docker", "port", name, "8080/tcp"], text=True).strip()
            host, port = published.split(":")
            if host != "127.0.0.1" or not port.isdigit():
                raise ValidationError("Unexpected non-loopback CI binding")
            origin = "http://" + published
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                try:
                    with client(origin).open(origin + "/realms/beadit/.well-known/openid-configuration", timeout=3) as response:
                        if response.status == 200:
                            break
                except (URLError, TimeoutError, OSError):
                    time.sleep(2)
            else:
                raise ValidationError("Fresh Keycloak did not become ready")
            print("PASS: disposable hashed realm imported")
            authorization(origin, "pilot-1", secrets.token_hex(32))
            print("PASS: incorrect password rejected")
            for index, tenant in enumerate(TENANTS):
                authorization(origin, f"pilot-{index + 1}", generated[index], tenant)
            print("PASS: both hashed credentials authenticated via authorization code + PKCE")
        except Exception:
            if created:
                # Extract only fixed event/error categories from the disposable
                # synthetic server's logs; no raw messages, paths or values.
                logs = subprocess.run(["docker", "logs", name], stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, check=False, timeout=20).stdout
                for marker in (b"LOGIN_ERROR", b"invalid_user_credentials", b"cookie_not_found",
                               b"invalid_code", b"NullPointerException", b"IllegalArgumentException",
                               b"InvalidKeySpecException", b"OutOfMemoryError", b"ModelException"):
                    if marker in logs:
                        print("Keycloak diagnostic category: " + marker.decode("ascii"))
            raise
        finally:
            if created:
                subprocess.run(["docker", "rm", "-f", name], check=True,
                               stdout=subprocess.DEVNULL, timeout=60)


if __name__ == "__main__":
    try:
        main()
    except ValidationError as exc:
        # Only fixed, test-defined diagnostic messages.
        print("FAIL: fresh Keycloak hashed realm validation: " + str(exc))
        raise SystemExit(1) from None
    except Exception as exc:
        # Only exception class, never token/password or request URL.
        print("FAIL: fresh Keycloak hashed realm validation: " + type(exc).__name__)
        raise SystemExit(1) from None
