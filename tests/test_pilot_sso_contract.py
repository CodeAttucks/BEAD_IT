"""Source contract checks; live browser and Keycloak acceptance are separate."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def source(path):
    return (ROOT / path).read_text(encoding="utf-8")

def test_fresh_login_preserves_pkce():
    oidc = source("app/pilot/oidc.ts")
    assert 'prompt:"login"' in oidc
    assert 'code_challenge_method:"S256"' in oidc
    assert 'q.get("state")!==pending.state' in oidc

def test_provider_logout_uses_fixed_registered_return():
    oidc = source("app/pilot/oidc.ts")
    assert 'client_id:client,post_logout_redirect_uri:redirect' in oidc
    assert 'issuer+"/protocol/openid-connect/logout?"' in oidc
    assert 'sessionStorage.removeItem(key)' in oidc.split("export function endLogin")[1]
    from deployment.realm import realm
    client = realm(["A" * 40, "B" * 40])["clients"][0]
    assert client["attributes"]["post.logout.redirect.uris"] == "http://localhost:3000/pilot"

def test_local_logout_precedes_provider_redirect():
    page = source("app/pilot/page.tsx")
    logout = page.split("async function logout(")[1].split("const coords=")[0]
    assert logout.index('action:"logout"') < logout.index("endLogin()")
    assert 'authenticated!==false' in logout
    assert 'setProject("")' in logout
    assert 'scope.current++' in logout
    assert "Switch account" in page

def test_project_listing_is_read_only_and_authenticated():
    route = source("app/api/pilot-session/route.ts")
    assert '(path==="/projects"&&body.payload===undefined)' in route
    assert route.index('if(!token)return expire') < route.index('path==="/projects"')
    assert 'Authorization:"Bearer "+token' in route
    assert 'if(body.action==="logout"){clear(req);return expire' in route

def test_project_onboarding_is_name_only_and_session_bound():
    route = source("app/api/pilot-session/route.ts")
    page = source("app/pilot/page.tsx")
    workspace = source("app/pilot/project-workspace.tsx")
    assert route.index('if(!token)return expire') < route.index('const create=body.action==="create-project"')
    assert 'Object.keys(body).some(k=>k!=="action"&&k!=="name")' in route
    assert 'const path=create?"/projects":body.path' in route
    assert 'const payload=create?{name:body.name.trim()}:body.payload' in route
    assert 'key={JSON.stringify([identity.subject,identity.tenant_id,identity.roles])}' in page
    assert 'if(identityKey.current!==nextKey){scope.current++;setProject("")' in page
    assert 'if(!active.current)return' in workspace
    assert 'action:"create-project",name:name.trim()' in workspace
