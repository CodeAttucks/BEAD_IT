import assert from "node:assert/strict";
const url="http://localhost:3000/api/pilot-session";
async function post(body,origin="http://localhost:3000",cookie=""){
 return fetch(url,{method:"POST",headers:{"Content-Type":"application/json",Origin:origin,Cookie:cookie},body:JSON.stringify(body)});
}
assert.equal((await post({action:"logout"},"https://example.invalid")).status,403);
assert.equal((await post(null)).status,400);
assert.equal((await post({action:"invalid"})).status,400);
assert.equal((await post({action:"login",code:"x",verifier:"invalid"})).status,400);
assert.equal((await post({action:"api",path:"/projects"})).status,401);
assert.equal((await post({action:"api",path:"/projects"},"http://localhost:3000","beadit_session="+"a".repeat(64))).status,401);
assert.equal((await post({action:"invalid",data:"x".repeat(65536)})).status,413);
const status=await fetch(url);
assert.deepEqual(await status.json(),{authenticated:false});
const logout=await post({action:"logout"});
assert.equal(logout.status,200);
assert.match(logout.headers.get("set-cookie")??"",/HttpOnly/i);
assert.match(logout.headers.get("set-cookie")??"",/SameSite=strict/i);
assert.match(logout.headers.get("set-cookie")??"",/Max-Age=0/i);
if(process.env.PILOT_COOKIE_SECURE!=="false") assert.match(logout.headers.get("set-cookie")??"",/; Secure(?:;|$)/i);
console.log("Unauthenticated gateway regression checks passed");
