const issuer="http://localhost:8080/realms/beadit";
const redirect="http://localhost:3000/pilot";
const client="beadit-pilot";
const key="beadit.pkce";
function encode(bytes:Uint8Array){return btoa(Array.from(bytes,b=>String.fromCharCode(b)).join("")).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");}
export async function beginLogin(){
 if(location.origin!=="http://localhost:3000")throw Error("Use local pilot origin");
 const verifier=encode(crypto.getRandomValues(new Uint8Array(32)));
 const state=encode(crypto.getRandomValues(new Uint8Array(32)));
 const challenge=encode(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(verifier))));
 sessionStorage.setItem(key,JSON.stringify({verifier,state,created:Date.now()}));
 const q=new URLSearchParams({client_id:client,redirect_uri:redirect,response_type:"code",scope:"openid",state,code_challenge:challenge,code_challenge_method:"S256"});
 location.assign(issuer+"/protocol/openid-connect/auth?"+q);
}
export async function finishLogin():Promise<string>{
 const q=new URLSearchParams(location.search);
 const saved=sessionStorage.getItem(key);
 sessionStorage.removeItem(key);
 history.replaceState(null,"",redirect);
 if(!saved||q.has("error")||!q.get("code"))throw Error("Invalid callback");
 const pending=JSON.parse(saved);
 if(q.get("state")!==pending.state||Date.now()-pending.created>300000||q.get("iss")!==issuer)throw Error("Invalid callback state");
 const response=await fetch(issuer+"/protocol/openid-connect/token",{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded"},body:new URLSearchParams({grant_type:"authorization_code",client_id:client,redirect_uri:redirect,code:q.get("code")!,code_verifier:pending.verifier}),cache:"no-store",credentials:"omit"});
 if(!response.ok)throw Error("Token exchange failed");
 const data=await response.json();
 if(typeof data.access_token!=="string"||data.access_token.length>8192)throw Error("Invalid token");
 return data.access_token;
}
