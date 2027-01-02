// Synthetic fixture against a real Next server built with a fixed HTTPS origin.
// The test transports HTTP on loopback and sets Host explicitly; it does not
// claim to verify CA trust, Caddy, Keycloak or live browser redirects.
import assert from "node:assert/strict";
import http from "node:http";
const hostname="beadit-pilot-example.duckdns.org";
const host=hostname+":9443";
const origin="https://"+host;
function request(body,{requestHost=host,requestOrigin=origin,cookie="",method="POST"}={}){
 return new Promise((resolve,reject)=>{
  const payload=method==="POST"?JSON.stringify(body):undefined;
  const headers={Host:requestHost,Origin:requestOrigin,Cookie:cookie,
   "Content-Type":"application/json","X-Forwarded-Host":"attacker.invalid"};
  if(payload!==undefined)headers["Content-Length"]=Buffer.byteLength(payload);
  const req=http.request({hostname:"127.0.0.1",port:3000,path:"/api/pilot-session",method,headers},res=>{
   let data="";res.on("data",chunk=>data+=chunk);
   res.on("end",()=>{try{resolve({status:res.statusCode,headers:res.headers,data:JSON.parse(data)});}catch(e){reject(e);}});
  });
  req.on("error",reject);req.setTimeout(10000,()=>req.destroy(Error("Request timed out")));req.end(payload);
 });
}
assert.equal((await request(null,{method:"GET",requestHost:"localhost:3000"})).status,403);
assert.equal((await request({action:"logout"},{requestOrigin:"https://attacker.invalid"})).status,403);
assert.equal((await request({action:"logout"},{requestOrigin:"https://"+hostname})).status,403);
assert.equal((await request(null,{method:"GET",requestHost:hostname})).status,403);
assert.equal((await request(null,{method:"GET",requestHost:hostname+":8443"})).status,403);
assert.equal((await request({action:"logout"},{requestHost:"attacker.invalid"})).status,403);
assert.equal((await request({action:"api",path:"/projects"})).status,401);
const login=await request({action:"login",code:"valid",verifier:"a".repeat(43)});
assert.equal(login.status,200);assert.deepEqual(login.data,{authenticated:true});
const setCookie=login.headers["set-cookie"][0];
assert.match(setCookie,/; Secure/i);assert.match(setCookie,/HttpOnly/i);assert.match(setCookie,/SameSite=strict/i);
const cookie=setCookie.split(";")[0];
assert.equal((await request(null,{method:"GET",cookie})).data.authenticated,true);
assert.equal((await request({action:"api",path:"/admin"}, {cookie})).status,400);
assert.equal((await request({action:"create-project",name:"No cookie"})).status,401);
assert.equal((await request({action:"create-project",name:"Other origin"},{cookie,requestOrigin:"https://attacker.invalid"})).status,403);
assert.equal((await request({action:"create-project",name:"Other host"},{cookie,requestHost:"attacker.invalid"})).status,403);
assert.equal((await request({action:"create-project",name:"Injected tenant",tenant_id:"other"},{cookie})).status,400);
assert.equal((await request({action:"api",path:"/projects",payload:{name:"Generic write"}},{cookie})).status,400);
const created=await request({action:"create-project",name:"Synthetic HTTPS project"},{cookie});
assert.equal(created.status,201);assert.equal(created.data.name,"Synthetic HTTPS project");
const listed=await request({action:"api",path:"/projects"},{cookie});
assert.equal(listed.status,200);assert.ok(listed.data.some(p=>p.id===created.data.id));
const logout=await request({action:"logout"},{cookie});
assert.equal(logout.status,200);assert.match(logout.headers["set-cookie"][0],/; Secure/i);
assert.equal((await request({action:"api",path:"/projects"},{cookie})).status,401);
assert.equal((await request({action:"create-project",name:"After logout"},{cookie})).status,401);
console.log("Trusted HTTPS origin/session fixture regression passed");
