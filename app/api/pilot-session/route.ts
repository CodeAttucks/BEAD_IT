import {NextRequest,NextResponse} from "next/server";
import {randomBytes,createCipheriv,createDecipheriv} from "node:crypto";
export const runtime="nodejs";
const origin="http://localhost:3000", issuer="http://localhost:8080/realms/beadit";
const cookie="beadit_session";
const key=randomBytes(32);
const sessions=new Map<string,{iv:Buffer;tag:Buffer;data:Buffer;expires:number}>();
const reply=(data:unknown,status=200)=>NextResponse.json(data,{status,headers:{"Cache-Control":"no-store"}});
function clear(req:NextRequest){const id=req.cookies.get(cookie)?.value;if(id)sessions.delete(id);}
function expire(res:NextResponse){res.cookies.set(cookie,"",{httpOnly:true,sameSite:"strict",path:"/",maxAge:0,secure:false});return res;}
function session(req:NextRequest){const id=req.cookies.get(cookie)?.value;const item=id?sessions.get(id):undefined;if(!item||item.expires<=Date.now()){if(id)sessions.delete(id);return null;}try{const d=createDecipheriv("aes-256-gcm",key,item.iv);d.setAuthTag(item.tag);return Buffer.concat([d.update(item.data),d.final()]).toString("utf8");}catch{if(id)sessions.delete(id);return null;}}
export async function GET(req:NextRequest){return reply({authenticated:Boolean(session(req))});}
export async function POST(req:NextRequest){
 if(req.headers.get("origin")!==origin||req.headers.get("host")!=="localhost:3000"||!req.headers.get("content-type")?.startsWith("application/json"))return reply({detail:"Invalid request origin"},403);
 try{
 const raw=await req.text();if(raw.length>65536)return reply({detail:"Request too large"},413);
 const body=JSON.parse(raw);
 if(body.action==="logout"){clear(req);return expire(reply({authenticated:false}));}
 if(body.action==="login"){
 if(typeof body.code!=="string"||body.code.length>4096||typeof body.verifier!=="string"||!/^[A-Za-z0-9_-]{43}$/.test(body.verifier))return reply({detail:"Invalid callback"},400);
 const response=await fetch((process.env.PILOT_IDENTITY_ORIGIN||"http://127.0.0.1:8080")+"/realms/beadit/protocol/openid-connect/token",{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded"},body:new URLSearchParams({grant_type:"authorization_code",client_id:"beadit-pilot",redirect_uri:origin+"/pilot",code:body.code,code_verifier:body.verifier}),cache:"no-store",signal:AbortSignal.timeout(5000),redirect:"error"});
 if(!response.ok)return reply({detail:"Sign-in failed"},401);
 const data=await response.json();if(typeof data.access_token!=="string"||data.access_token.length>8192||!Number.isFinite(data.expires_in)||data.expires_in<=0)return reply({detail:"Invalid token response"},401);
 for(const [id,item] of sessions)if(item.expires<=Date.now())sessions.delete(id);
 clear(req);if(sessions.size>=100)return reply({detail:"Session capacity reached"},503);
 const id=randomBytes(32).toString("hex"),iv=randomBytes(12),cipher=createCipheriv("aes-256-gcm",key,iv);
 const encrypted=Buffer.concat([cipher.update(data.access_token,"utf8"),cipher.final()]);
 const seconds=Math.min(900,Math.floor(data.expires_in));
 sessions.set(id,{iv,tag:cipher.getAuthTag(),data:encrypted,expires:Date.now()+seconds*1000});
 const res=reply({authenticated:true});res.cookies.set(cookie,id,{httpOnly:true,sameSite:"strict",path:"/",maxAge:seconds,secure:false});return res;
 }
 if(body.action!=="api")return reply({detail:"Invalid action"},400);
 const token=session(req);if(!token)return expire(reply({detail:"Session expired"},401));
 const path=body.path;
 if(typeof path!=="string"||path.length>512||!/^\/(projects\/[0-9a-f-]{36}\/(spatial-assets|tasks(?:\/[0-9a-f-]{36}\/execute)?|commercial-records|target-score|financial-scenario|recommendations)|recommendations\/[0-9a-f-]{36}\/decision)(\?limit=100&offset=\d{1,6})?$/i.test(path))return reply({detail:"Unsupported endpoint"},400);
 const response=await fetch((process.env.PILOT_API_ORIGIN||"http://127.0.0.1:8000")+"/api/v1"+path,{method:body.payload===undefined?"GET":"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:body.payload===undefined?undefined:JSON.stringify(body.payload),cache:"no-store",signal:AbortSignal.timeout(15000),redirect:"error"});
 if(response.status===401){clear(req);return expire(reply({detail:"Session expired"},401));}
 if(!response.ok)return reply({detail:response.status===403?"Not authorized":response.status===409?"Conflict; reload before retrying":"Request failed"},response.status);
 return reply(await response.json(),response.status);
 }catch{return reply({detail:"Local service unavailable"},503);}
}
