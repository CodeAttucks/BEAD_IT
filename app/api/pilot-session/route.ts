import {NextRequest,NextResponse} from "next/server";
import {randomBytes,createCipheriv,createDecipheriv} from "node:crypto";
import {pilotOrigin as origin} from "../../pilot/pilot-config";
export const runtime="nodejs";
const host=new URL(origin).host;
const cookie="beadit_session";
// Secure by default; set PILOT_COOKIE_SECURE=false only for isolated local HTTP development.
const secureCookie=()=>origin.startsWith("https://")||process.env.PILOT_COOKIE_SECURE!=="false";
const key=randomBytes(32);
const sessions=new Map<string,{iv:Buffer;tag:Buffer;data:Buffer;expires:number}>();
const reply=(data:unknown,status=200)=>NextResponse.json(data,{status,headers:{"Cache-Control":"no-store"}});
function clear(req:NextRequest){const id=req.cookies.get(cookie)?.value;if(id)sessions.delete(id);}
function expire(res:NextResponse){res.cookies.set(cookie,"",{httpOnly:true,sameSite:"strict",path:"/",maxAge:0,secure:secureCookie()});return res;}
function session(req:NextRequest){const id=req.cookies.get(cookie)?.value;const item=id?sessions.get(id):undefined;if(!item||item.expires<=Date.now()){if(id)sessions.delete(id);return null;}try{const d=createDecipheriv("aes-256-gcm",key,item.iv);d.setAuthTag(item.tag);return Buffer.concat([d.update(item.data),d.final()]).toString("utf8");}catch{if(id)sessions.delete(id);return null;}}
// Display-only claims from the access token received directly from the configured
// identity provider. The API independently verifies JWTs and enforces authorization.
function identityClaims(token:string){
 try{
  const parts=token.split(".");if(parts.length!==3)return null;
  const c=JSON.parse(Buffer.from(parts[1],"base64url").toString("utf8"));
  const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  if(typeof c.sub!=="string"||typeof c.tenant_id!=="string"||!uuid.test(c.tenant_id))return null;
  return {subject:c.sub.slice(0,200),username:typeof c.preferred_username==="string"?c.preferred_username.slice(0,200):null,tenant_id:c.tenant_id,roles:Array.isArray(c.realm_access?.roles)?c.realm_access.roles.filter((r:unknown)=>typeof r==="string").slice(0,50).map((r:string)=>r.slice(0,100)):[]};
 }catch{return null;}
}
export async function GET(req:NextRequest){
 if(req.headers.get("host")!==host)return reply({detail:"Invalid host"},403);
 const token=session(req);if(!token)return expire(reply({authenticated:false}));
 const id=req.cookies.get(cookie)?.value;const item=id?sessions.get(id):undefined;
 return reply({authenticated:true,identity:identityClaims(token),expires_at:item?new Date(item.expires).toISOString():null});
}
export async function POST(req:NextRequest){
 if(req.headers.get("origin")!==origin||req.headers.get("host")!==host||!req.headers.get("content-type")?.startsWith("application/json"))return reply({detail:"Invalid request origin"},403);
 try{
 const reader=req.body?.getReader();if(!reader)return reply({detail:"Missing body"},400);
 const chunks:Uint8Array[]=[];let size=0;
 while(true){const part=await reader.read();if(part.done)break;size+=part.value.byteLength;if(size>65536){await reader.cancel();return reply({detail:"Request too large"},413);}chunks.push(part.value);}
 const raw=Buffer.concat(chunks).toString("utf8");
 let body;try{body=JSON.parse(raw);}catch{return reply({detail:"Invalid JSON"},400);}
 if(!body||typeof body!=="object"||Array.isArray(body))return reply({detail:"Invalid body"},400);
 if(body.action==="logout"){clear(req);return expire(reply({authenticated:false}));}
 if(body.action==="login"){
 if(typeof body.code!=="string"||body.code.length>4096||typeof body.verifier!=="string"||!/^[A-Za-z0-9_-]{43}$/.test(body.verifier))return reply({detail:"Invalid callback"},400);
 const response=await fetch((process.env.PILOT_IDENTITY_ORIGIN||"http://127.0.0.1:8080")+"/realms/beadit/protocol/openid-connect/token",{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded"},body:new URLSearchParams({grant_type:"authorization_code",client_id:"beadit-pilot",redirect_uri:origin+"/pilot",code:body.code,code_verifier:body.verifier}),cache:"no-store",signal:AbortSignal.timeout(5000),redirect:"error"});
 if(!response.ok)return reply({detail:"Sign-in failed"},401);
 const data=await response.json();if(typeof data.access_token!=="string"||data.access_token.length>8192||!Number.isFinite(data.expires_in)||data.expires_in<1)return reply({detail:"Invalid token response"},401);
 for(const [id,item] of sessions)if(item.expires<=Date.now())sessions.delete(id);
 clear(req);if(sessions.size>=100)return reply({detail:"Session capacity reached"},503);
 const id=randomBytes(32).toString("hex"),iv=randomBytes(12),cipher=createCipheriv("aes-256-gcm",key,iv);
 const encrypted=Buffer.concat([cipher.update(data.access_token,"utf8"),cipher.final()]);
 const seconds=Math.min(900,Math.floor(data.expires_in));
 sessions.set(id,{iv,tag:cipher.getAuthTag(),data:encrypted,expires:Date.now()+seconds*1000});
 const res=reply({authenticated:true});res.cookies.set(cookie,id,{httpOnly:true,sameSite:"strict",path:"/",maxAge:seconds,secure:secureCookie()});return res;
 }
 if(body.action!=="api"&&body.action!=="create-project")return reply({detail:"Invalid action"},400);
 const token=session(req);if(!token)return expire(reply({detail:"Session expired"},401));
 const create=body.action==="create-project";
 // Dedicated name-only onboarding action; the API derives tenant and authorizes the role.
 if(create&&(Object.keys(body).some(k=>k!=="action"&&k!=="name")||typeof body.name!=="string"||body.name.trim().length<1||body.name.trim().length>200||/[\u0000-\u001f\u007f]/.test(body.name)))return reply({detail:"Invalid project name or fields"},400);
 const path=create?"/projects":body.path;
 if(!create&&(typeof path!=="string"||path.length>512||!(path==="/projects"&&body.payload===undefined)&&!/^\/(projects\/[0-9a-f-]{36}\/(spatial-assets|tasks(?:\/[0-9a-f-]{36}\/execute)?|commercial-records(?:\/[0-9a-f-]{36}\/transition)?|target-score|financial-scenario|recommendations)|recommendations\/[0-9a-f-]{36}\/decision)(\?limit=100&offset=\d{1,6})?$/i.test(path)))return reply({detail:"Unsupported endpoint"},400);
 const payload=create?{name:body.name.trim()}:body.payload;
 const response=await fetch((process.env.PILOT_API_ORIGIN||"http://127.0.0.1:8000")+"/api/v1"+path,{method:payload===undefined?"GET":"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:payload===undefined?undefined:JSON.stringify(payload),cache:"no-store",signal:AbortSignal.timeout(15000),redirect:"error"});
 if(response.status===401){clear(req);return expire(reply({detail:"Session expired"},401));}
 if(!response.ok)return reply({detail:response.status===403?"Not authorized":response.status===409?"Conflict; reload before retrying":"Request failed"},response.status);
 return reply(await response.json(),response.status);
 }catch{return reply({detail:"Local service unavailable"},503);}
}
