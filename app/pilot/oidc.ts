import {pilotOrigin} from "./pilot-config";
const issuer=pilotOrigin==="http://localhost:3000"?"https://localhost:6443/realms/beadit":pilotOrigin+"/realms/beadit";
const redirect=pilotOrigin+"/pilot";
const client="beadit-pilot";
const key="beadit.pkce";
function encode(bytes:Uint8Array){return btoa(Array.from(bytes,b=>String.fromCharCode(b)).join("")).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");}
export async function beginLogin(){
 if(location.origin!==pilotOrigin)throw Error("Use configured pilot origin");
 const verifier=encode(crypto.getRandomValues(new Uint8Array(32)));
 const state=encode(crypto.getRandomValues(new Uint8Array(32)));
 const challenge=encode(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(verifier))));
 sessionStorage.setItem(key,JSON.stringify({verifier,state,created:Date.now()}));
 const q=new URLSearchParams({client_id:client,redirect_uri:redirect,response_type:"code",scope:"openid",prompt:"login",state,code_challenge:challenge,code_challenge_method:"S256"});
 location.assign(issuer+"/protocol/openid-connect/auth?"+q);
}
export async function finishLogin():Promise<boolean>{
 if(location.origin!==pilotOrigin)throw Error("Use configured pilot origin");
 const q=new URLSearchParams(location.search);
 const saved=sessionStorage.getItem(key);
 sessionStorage.removeItem(key);
 history.replaceState(null,"",redirect);
 if(!saved||q.has("error")||!q.get("code"))throw Error("Invalid callback");
 const pending=JSON.parse(saved);
 if(q.get("state")!==pending.state||Date.now()-pending.created>300000||q.get("iss")!==issuer)throw Error("Invalid callback state");
 const response=await fetch("/api/pilot-session",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:"login",code:q.get("code"),verifier:pending.verifier}),cache:"no-store"});
 if(!response.ok)throw Error("Token exchange failed");
 return true;
}

// RP-initiated logout without exposing ID or access tokens to the browser.
// Keycloak may request confirmation when no ID token hint is supplied.
export function endLogin(){
 if(location.origin!==pilotOrigin)throw Error("Use configured pilot origin");
 sessionStorage.removeItem(key);
 const q=new URLSearchParams({client_id:client,post_logout_redirect_uri:redirect});
 location.assign(issuer+"/protocol/openid-connect/logout?"+q);
}
