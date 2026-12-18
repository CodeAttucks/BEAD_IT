"use client";
import {useEffect,useState,useRef} from "react";
import "./pilot.css";
import ApprovalPanel from "./approval";
import FinancialPanel from "./financial";
import {beginLogin,finishLogin} from "./oidc";
type Feature={id:string;properties:{label:string;kind:string};geometry:{type:string;coordinates:number[]|number[][]}};
export default function Pilot(){
 const [tasks,setTasks]=useState<{id:string;kind:string;completed:boolean;attempts:number;recommendation_id?:string}[]|null>(null);const [crm,setCrm]=useState<Record<string,unknown>[]|null>(null);const [score,setScore]=useState<number|null>(null);
 const [token,setToken]=useState("");const [project,setProject]=useState("");const [result,setResult]=useState("");const [features,setFeatures]=useState<Feature[]>([]);const [agent,setAgent]=useState("executive");const [task,setTask]=useState("");
 useEffect(()=>{if(new URLSearchParams(location.search).has("code")||new URLSearchParams(location.search).has("error"))finishLogin().then(setToken).catch(()=>setResult("Sign-in failed. Start a new sign-in."));},[]);
 const scope=useRef(0);
 async function call(path:string,body?:object,global=false){
  const requestScope=scope.current;
  try{
   if(!token)throw Error("Sign in first");
   if(!/^[0-9a-f-]{36}$/i.test(project))throw Error("Enter a project UUID");
   const response=await fetch("/pilot-api/api/v1/"+(global?"":"projects/"+project)+path,{method:body?"POST":"GET",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined,cache:"no-store"});
   const data=await response.json();if(requestScope!==scope.current)return;setResult(JSON.stringify(data,null,2));if(!response.ok){if(response.status===401){scope.current++;setToken("");setFeatures([]);setTasks(null);setCrm(null);setScore(null);setTask("");setResult("Session ended. Please sign in again.");}return;}
   if(path==="/tasks"&&!body&&Array.isArray(data))setTasks(data);
   if(path==="/commercial-records"&&!body&&Array.isArray(data))setCrm(data);
   if(path==="/target-score"&&typeof data.score==="number")setScore(data.score);
   if(path==="/spatial-assets"&&!body)setFeatures(data.features);
   if(path==="/tasks"&&body)setTask(data.id);
   return data;
  }catch{if(requestScope===scope.current)setResult("Request failed. Check local API, project and token.");}
 }
 const xy=(p:number[])=>[(p[0]+180)*2,(90-p[1])*2];
 return <main className="pilot-shell"><header className="pilot-hero"><small>BEAD_IT™ / INVESTOR PILOT</small><h1>Executive Command Center</h1><p>Broadband infrastructure · Advisory automation · Commercial intelligence</p><small>Synthetic data only • Human-supervised decisions</small></header><nav className="pilot-nav" aria-label="Dashboard sections"><a href="#infrastructure">Infrastructure</a><a href="#agents">AI program office</a><a href="#commercial">Commercial intelligence</a><a href="#approval">Human approval</a><a href="#financial">Financial intelligence</a><a href="#evidence">Evidence</a></nav>
 <button onClick={()=>beginLogin().catch(()=>setResult("Unable to start sign-in."))}>Sign in with BEAD_IT</button> <button onClick={()=>{scope.current++;setToken("");setFeatures([]);setTasks(null);setCrm(null);setScore(null);setTask("");setProject("");setResult("");}}>Clear local session</button> <span>{token?"Signed in":"Not signed in"}</span><br/>
 <label>Project UUID <input value={project} onChange={e=>{scope.current++;setProject(e.target.value);setFeatures([]);setTasks(null);setCrm(null);setScore(null);setTask("");setResult("");}}/></label>
 <div className="pilot-kpis">{[["Spatial assets",features.length?String(features.length):"—"],["Completed tasks",tasks?String(tasks.filter(t=>t.completed).length)+"/"+tasks.length:"—"],["Commercial records",crm?String(crm.length):"—"],["Target score",score===null?"—":score+"/100"]].map(([label,value])=><div key={label}><small>{label}</small><strong>{value}</strong></div>)}</div><section id="infrastructure"><h2>Spatial infrastructure</h2><p>{features.length} loaded assets · {new Set(features.filter(f=>f.geometry.type==="Point").map(f=>JSON.stringify(f.geometry.coordinates))).size} distinct point locations. Coincident assets may overlap.</p><button onClick={()=>call("/spatial-assets",{label:"Synthetic tower",kind:"tower",coordinates:[[-120,47]]})}>Add synthetic tower</button> <button onClick={()=>call("/spatial-assets")}>Load map</button>
 <svg viewBox="0 0 720 360" style={{width:"100%",background:"#e6eef2"}} aria-label="Synthetic spatial asset map">{features.map(f=>f.geometry.type==="Point"?<circle key={f.id} cx={xy(f.geometry.coordinates as number[])[0]} cy={xy(f.geometry.coordinates as number[])[1]} r="5" fill="#126b68"><title>{f.properties.label}</title></circle>:<polyline key={f.id} points={(f.geometry.coordinates as number[][]).map(p=>xy(p).join(",")).join(" ")} fill="none" stroke="#126b68" strokeWidth="3"/>)}</svg></section>
 <section id="agents"><h2>AI program office</h2><select value={agent} onChange={e=>setAgent(e.target.value)}>{["executive","construction","financial","compliance","procurement","risk_security","sales","customer_service"].map(a=><option key={a}>{a}</option>)}</select> <button onClick={()=>call("/tasks",{id:crypto.randomUUID(),agent})}>Queue</button> <button disabled={!task} onClick={()=>call("/tasks/"+task+"/execute",{})}>Execute for review</button> <button onClick={()=>call("/tasks")}>Task register</button>
 {tasks&&<div className="pilot-table"><table><thead><tr><th>Agent</th><th>Execution</th><th>Attempts</th><th>Recommendation</th></tr></thead><tbody>{tasks.map(t=><tr key={t.id}><td>{t.kind.replaceAll("_"," ")}</td><td>{t.completed?"Completed":"Pending"}</td><td>{t.attempts}</td><td>{t.recommendation_id?"Generated":"—"}</td></tr>)}</tbody></table></div>}<p>Execution does not establish recommendation accuracy or approval.</p></section><section id="commercial"><h2>Commercial intelligence</h2><button onClick={()=>call("/commercial-records",{kind:"opportunity",title:"Synthetic carrier",notes:"Demo opportunity"})}>Create opportunity</button> <button onClick={()=>call("/commercial-records")}>CRM register</button> <button onClick={()=>call("/target-score",{coverage_gap:80,fiber_proximity:90,public_safety:60,enterprise_demand:70})}>Score synthetic target</button>
 {score!==null&&<div className="pilot-score"><strong>{score}/100</strong><progress max={100} value={score}/><p>Advisory synthetic targeting score</p></div>}{crm&&<div className="pilot-table"><table><thead><tr><th>Type</th><th>Record ID</th></tr></thead><tbody>{crm.map((r,i)=><tr key={String(r.id??i)}><td>{String(r.kind??"Record")}</td><td>{String(r.id??"—")}</td></tr>)}</tbody></table></div>}</section><ApprovalPanel key={"approval:"+project+":"+Boolean(token)} enabled={Boolean(token)&&/^[0-9a-f-]{36}$/i.test(project)} load={offset=>call("/recommendations?limit=100&offset="+offset)} decide={(id,body)=>call("recommendations/"+encodeURIComponent(id)+"/decision",body,true)}/><FinancialPanel key={project+":"+Boolean(token)} enabled={Boolean(token)&&/^[0-9a-f-]{36}$/i.test(project)} calculate={body=>call("/financial-scenario",body)}/><details id="evidence"><summary>Technical API evidence</summary><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{result}</pre></details></main>
}
