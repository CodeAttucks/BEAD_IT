"use client";
import {useEffect,useState,useRef} from "react";
import "./pilot.css";
import CRMTransition from "./crm-transition";
import ApprovalPanel from "./approval";
import FinancialPanel from "./financial";
import ProjectWorkspace from "./project-workspace";
import {beginLogin,finishLogin,endLogin} from "./oidc";
type Feature={id:string;properties:{label:string;kind:string};geometry:{type:string;coordinates:number[]|number[][]}};
type SessionIdentity={subject:string;username:string|null;tenant_id:string;roles:string[]};
export default function Pilot(){
 const [identity,setIdentity]=useState<SessionIdentity|null>(null);const [expires,setExpires]=useState<string|null>(null);
 const [tasks,setTasks]=useState<{id:string;kind:string;completed:boolean;attempts:number;recommendation_id?:string}[]|null>(null);const [crm,setCrm]=useState<Record<string,unknown>[]|null>(null);const [score,setScore]=useState<number|null>(null);
 const [notice,setNotice]=useState("");
 const [token,setToken]=useState(false);const [project,setProject]=useState("");const [result,setResult]=useState("");const [features,setFeatures]=useState<Feature[]>([]);const [agent,setAgent]=useState("executive");const [task,setTask]=useState("");
 const scope=useRef(0);
 const sessionGeneration=useRef(0);
 const loggingOut=useRef(false);const identityKey=useRef<string|null>(null);
 useEffect(()=>{
  let stopped=false;let timer:ReturnType<typeof setInterval>|undefined;
  async function refresh(){
   if(loggingOut.current)return;
   const generation=sessionGeneration.current;
   try{
    const r=await fetch("/api/pilot-session",{cache:"no-store"});const d=await r.json();
    if(stopped||generation!==sessionGeneration.current)return;
    if(!r.ok||d.authenticated!==true)throw Error("Session unavailable");
    const nextKey=d.identity?JSON.stringify([d.identity.subject,d.identity.tenant_id,d.identity.roles]):null;
    if(identityKey.current!==nextKey){scope.current++;setProject("");setFeatures([]);setTasks(null);setCrm(null);setScore(null);setTask("");setResult("");identityKey.current=nextKey;}
    setIdentity(d.identity??null);setExpires(d.expires_at??null);setToken(true);
   }catch{
    if(stopped||generation!==sessionGeneration.current)return;
    scope.current++;identityKey.current=null;setProject("");setToken(false);setIdentity(null);setExpires(null);setFeatures([]);setTasks(null);setCrm(null);setScore(null);setTask("");setResult("");
   }
  }
  async function initialize(){
   try{if(new URLSearchParams(location.search).has("code")||new URLSearchParams(location.search).has("error"))await finishLogin();}catch{if(!stopped)setNotice("Sign-in failed. Start a new sign-in.");}
   if(stopped)return;await refresh();if(!stopped)timer=setInterval(refresh,5000);
  }
  void initialize();return()=>{stopped=true;if(timer)clearInterval(timer);};
 },[]);
 async function call(path:string,body?:object,global=false){
  const requestScope=scope.current;setNotice("");
  try{
   if(!token)throw Error("Sign in first");
   if(!/^[0-9a-f-]{36}$/i.test(project))throw Error("Enter a project UUID");
   const response=await fetch("/api/pilot-session",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:"api",path:"/"+(global?"":"projects/"+project)+path,payload:body}),cache:"no-store"});
   const data=await response.json();if(requestScope!==scope.current)return;setResult(JSON.stringify(data,null,2));if(!response.ok){setNotice(typeof data.detail==="string"?data.detail:"Request failed");if(response.status===401){sessionGeneration.current++;scope.current++;identityKey.current=null;setProject("");setIdentity(null);setExpires(null);setToken(false);setFeatures([]);setTasks(null);setCrm(null);setScore(null);setTask("");setResult("Session ended. Please sign in again.");}return;}
   if(path==="/tasks"&&!body&&Array.isArray(data))setTasks(data);
   if(path==="/commercial-records"&&!body&&Array.isArray(data))setCrm(data);
   if(path==="/target-score"&&typeof data.score==="number")setScore(data.score);
   if(path==="/spatial-assets"&&!body)setFeatures(data.features);
   if(path==="/tasks"&&body)setTask(data.id);
   return data;
  }catch{if(requestScope===scope.current){setResult("Request failed. Check sign-in, project and local API.");setNotice("Request failed. Check sign-in, project and local API.");}}
 }
 async function logout(switchAccount:boolean){
  loggingOut.current=true;sessionGeneration.current++;scope.current++;identityKey.current=null;
  setIdentity(null);setExpires(null);setToken(false);setFeatures([]);setTasks(null);setCrm(null);setScore(null);setTask("");setProject("");setResult("");setNotice("");
  try{
   const r=await fetch("/api/pilot-session",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:"logout"}),cache:"no-store"});
   if(!r.ok||(await r.json()).authenticated!==false)throw Error("Local logout failed");
   // Both actions terminate the provider session. After returning, Sign in
   // always requests fresh credentials, including for account switching.
   if(switchAccount)setNotice("After confirming logout, sign in with the other account.");
   endLogin();
  }catch{setNotice("Logout not confirmed. Retry sign out before switching accounts.");}
  finally{sessionGeneration.current++;}
 }
 function selectProject(id:string){scope.current++;setProject(id);setFeatures([]);setTasks(null);setCrm(null);setScore(null);setTask("");setResult("");setNotice("");}
 const coords=features.flatMap(f=>f.geometry.type==="Point"?[f.geometry.coordinates as number[]]:f.geometry.coordinates as number[][]);
 const minX=coords.length?Math.min(...coords.map(p=>p[0])):-180,maxX=coords.length?Math.max(...coords.map(p=>p[0])):180,minY=coords.length?Math.min(...coords.map(p=>p[1])):-90,maxY=coords.length?Math.max(...coords.map(p=>p[1])):90;
 const xy=(p:number[])=>[360+(p[0]-(minX+maxX)/2)*640/Math.max(maxX-minX,1),180-(p[1]-(minY+maxY)/2)*280/Math.max(maxY-minY,1)];
 return <main className="pilot-shell"><header className="pilot-hero"><small>BEAD_IT™ / INVESTOR PILOT</small><h1>Executive Command Center</h1><p>Broadband infrastructure · Advisory automation · Commercial intelligence</p><small>Synthetic data only • Human-supervised decisions</small></header><nav className="pilot-nav" aria-label="Dashboard sections"><a href="#infrastructure">Infrastructure</a><a href="#agents">AI program office</a><a href="#commercial">Commercial intelligence</a><a href="#approval">Human approval</a><a href="#financial">Financial intelligence</a><a href="#evidence">Evidence</a></nav>
 <button disabled={token} onClick={()=>beginLogin().catch(()=>setResult("Unable to start sign-in."))}>Sign in with BEAD_IT</button> <button onClick={()=>void logout(false)}>Sign out of pilot</button> <button disabled={!token} onClick={()=>void logout(true)}>Switch account</button> <span role="status">{token?"Signed in":"Not signed in"}</span><br/>
 <section aria-label="Session identity" style={{border:"1px solid #d5e1e5",borderRadius:8,padding:12,margin:"12px 0"}}><h2>Session identity</h2>{token?identity?<><p><strong>{identity.username??identity.subject}</strong> · {identity.roles.join(", ")||"No realm roles reported"}</p><p>Tenant: <code>{identity.tenant_id}</code></p><p>Session expires: {expires?new Date(expires).toLocaleString():"Unavailable"}</p><small>Identity provider claims for display; API authorization is enforced separately.</small></>:<p>Identity claims unavailable. Do not use this session for tenant acceptance testing.</p>:<p>Not signed in</p>}</section>
 {token&&identity&&<ProjectWorkspace key={JSON.stringify([identity.subject,identity.tenant_id,identity.roles])} selected={project} canCreate={identity.roles.some(r=>r==="program_manager"||r==="tenant_admin")} onSelect={id=>{if(!loggingOut.current&&identityKey.current===JSON.stringify([identity.subject,identity.tenant_id,identity.roles]))selectProject(id);}}/>}
 <label>Project UUID <input value={project} onChange={e=>selectProject(e.target.value)}/></label>
 {notice&&<p role="alert">{notice}</p>}<div className="pilot-kpis">{[["Spatial assets",features.length?String(features.length):"—"],["Completed tasks",tasks?String(tasks.filter(t=>t.completed).length)+"/"+tasks.length:"—"],["Commercial records",crm?String(crm.length):"—"],["Target score",score===null?"—":score+"/100"]].map(([label,value])=><div key={label}><small>{label}</small><strong>{value}</strong></div>)}</div><section id="infrastructure"><h2>Spatial infrastructure</h2><p>{features.length} loaded assets · {new Set(features.filter(f=>f.geometry.type==="Point").map(f=>JSON.stringify(f.geometry.coordinates))).size} distinct point locations. Coincident assets may overlap.</p><button onClick={()=>call("/spatial-assets",{label:"Synthetic tower",kind:"tower",coordinates:[[-120,47]]})}>Add synthetic tower</button> <button onClick={()=>call("/spatial-assets")}>Load map</button>
 <svg viewBox="0 0 720 360" style={{width:"100%",background:"#e6eef2"}} aria-label="Synthetic spatial asset map">{features.map(f=>f.geometry.type==="Point"?<circle key={f.id} cx={xy(f.geometry.coordinates as number[])[0]} cy={xy(f.geometry.coordinates as number[])[1]} r="5" fill="#126b68"><title>{f.properties.label}</title></circle>:<polyline key={f.id} points={(f.geometry.coordinates as number[][]).map(p=>xy(p).join(",")).join(" ")} fill="none" stroke="#126b68" strokeWidth="3"/>)}</svg></section>
 <section id="agents"><h2>AI program office</h2><select value={agent} onChange={e=>setAgent(e.target.value)}>{["executive","construction","financial","compliance","procurement","risk_security","sales","customer_service"].map(a=><option key={a}>{a}</option>)}</select> <button onClick={()=>call("/tasks",{id:crypto.randomUUID(),agent})}>Queue</button> <button disabled={!task} onClick={()=>call("/tasks/"+task+"/execute",{})}>Execute for review</button> <button onClick={()=>call("/tasks")}>Task register</button>
 {tasks&&<div className="pilot-table"><table><thead><tr><th>Agent</th><th>Execution</th><th>Attempts</th><th>Recommendation</th></tr></thead><tbody>{tasks.map(t=><tr key={t.id}><td>{t.kind.replaceAll("_"," ")}</td><td>{t.completed?"Completed":"Pending"}</td><td>{t.attempts}</td><td>{t.recommendation_id?"Generated":"—"}</td></tr>)}</tbody></table></div>}<p>Execution does not establish recommendation accuracy or approval.</p></section><section id="commercial"><h2>Commercial intelligence</h2><button onClick={()=>call("/commercial-records",{kind:"opportunity",title:"Synthetic carrier",notes:"Demo opportunity"})}>Create opportunity</button> <button onClick={()=>call("/commercial-records")}>CRM register</button> <button onClick={()=>call("/target-score",{coverage_gap:80,fiber_proximity:90,public_safety:60,enterprise_demand:70})}>Score synthetic target</button>
 {score!==null&&<div className="pilot-score"><strong>{score}/100</strong><progress max={100} value={score}/><p>Advisory synthetic targeting score</p></div>}{crm&&<div className="pilot-kpis">{["new","qualified","proposal","negotiation","won","lost"].map(stage=><div key={stage}><small>{stage} opportunities (loaded)</small><strong>{crm.filter(r=>r.kind==="opportunity"&&r.stage===stage).length}</strong></div>)}</div>}{crm&&<div className="pilot-table"><table><thead><tr><th>Type</th><th>Title</th><th>Stage</th><th>Record ID</th><th>Lifecycle</th></tr></thead><tbody>{crm.map((r,i)=><tr key={String(r.id??i)}><td>{String(r.kind??"Record")}</td><td>{String((r.payload as {title?:string}|undefined)?.title??"—")}</td><td>{String(r.stage??"—")}</td><td>{String(r.id??"—")}</td><td><CRMTransition key={String(r.id)+":"+String(r.stage)} record={r} enabled={token} transition={async(body)=>{const result=await call("/commercial-records/"+encodeURIComponent(String(r.id))+"/transition",body);if(result){await call("/commercial-records");return true;}return false;}}/></td></tr>)}</tbody></table></div>}</section><ApprovalPanel key={"approval:"+project+":"+Boolean(token)} enabled={Boolean(token)&&/^[0-9a-f-]{36}$/i.test(project)} load={offset=>call("/recommendations?limit=100&offset="+offset)} decide={(id,body)=>call("recommendations/"+encodeURIComponent(id)+"/decision",body,true)}/><FinancialPanel key={project+":"+Boolean(token)} enabled={Boolean(token)&&/^[0-9a-f-]{36}$/i.test(project)} calculate={body=>call("/financial-scenario",body)}/><section aria-label="Executive evidence export"><h2>Executive evidence export</h2><p>Loaded synthetic dashboard counts only; not a complete audit or acceptance report.</p><button disabled={!token||!project} onClick={()=>{const report={project,generated_at:new Date().toISOString(),scope:"loaded dashboard records only",spatial_assets:features.length,tasks:tasks===null?null:{loaded:tasks.length,completed:tasks.filter(t=>t.completed).length},commercial_records:crm===null?null:crm.length,target_score:score};const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));const link=document.createElement("a");link.href=url;link.download="beadit-pilot-summary.json";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}}>Export dashboard summary</button></section><details id="evidence"><summary>Technical API evidence</summary><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{result}</pre></details></main>
}
