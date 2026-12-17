"use client";
import {useEffect,useState} from "react";
import {beginLogin,finishLogin} from "./oidc";
type Feature={id:string;properties:{label:string;kind:string};geometry:{type:string;coordinates:number[]|number[][]}};
export default function Pilot(){
 const [token,setToken]=useState("");const [project,setProject]=useState("");const [result,setResult]=useState("");const [features,setFeatures]=useState<Feature[]>([]);const [agent,setAgent]=useState("executive");const [task,setTask]=useState("");
 useEffect(()=>{if(new URLSearchParams(location.search).has("code")||new URLSearchParams(location.search).has("error"))finishLogin().then(setToken).catch(()=>setResult("Sign-in failed. Start a new sign-in."));},[]);
 async function call(path:string,body?:object){
  try{
   if(!token)throw Error("Sign in first");
   if(!/^[0-9a-f-]{36}$/i.test(project))throw Error("Enter a project UUID");
   const response=await fetch("/pilot-api/api/v1/projects/"+project+path,{method:body?"POST":"GET",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined,cache:"no-store"});
   const data=await response.json();setResult(JSON.stringify(data,null,2));if(!response.ok)return;
   if(path==="/spatial-assets"&&!body)setFeatures(data.features);
   if(path==="/tasks"&&body)setTask(data.id);
  }catch{setResult("Request failed. Check local API, project and token.");}
 }
 const xy=(p:number[])=>[(p[0]+180)*2,(90-p[1])*2];
 return <main style={{padding:24,maxWidth:1000,margin:"auto"}}><h1>BEAD_IT investor pilot</h1><p>Synthetic data only. Human-supervised advisory workflows.</p>
 <button onClick={()=>beginLogin().catch(()=>setResult("Unable to start sign-in."))}>Sign in with BEAD_IT</button> <button onClick={()=>{setToken("");setFeatures([]);setTask("");setProject("");setResult("");}}>Clear local session</button> <span>{token?"Signed in":"Not signed in"}</span><br/>
 <label>Project UUID <input value={project} onChange={e=>setProject(e.target.value)}/></label>
 <h2>Spatial infrastructure</h2><button onClick={()=>call("/spatial-assets",{label:"Synthetic tower",kind:"tower",coordinates:[[-120,47]]})}>Add synthetic tower</button> <button onClick={()=>call("/spatial-assets")}>Load map</button>
 <svg viewBox="0 0 720 360" style={{width:"100%",background:"#e6eef2"}} aria-label="Synthetic spatial asset map">{features.map(f=>f.geometry.type==="Point"?<circle key={f.id} cx={xy(f.geometry.coordinates as number[])[0]} cy={xy(f.geometry.coordinates as number[])[1]} r="5" fill="#126b68"><title>{f.properties.label}</title></circle>:<polyline key={f.id} points={(f.geometry.coordinates as number[][]).map(p=>xy(p).join(",")).join(" ")} fill="none" stroke="#126b68" strokeWidth="3"/>)}</svg>
 <h2>Agent tasks</h2><select value={agent} onChange={e=>setAgent(e.target.value)}>{["executive","construction","financial","compliance","procurement","risk_security","sales","customer_service"].map(a=><option key={a}>{a}</option>)}</select> <button onClick={()=>call("/tasks",{id:crypto.randomUUID(),agent})}>Queue</button> <button disabled={!task} onClick={()=>call("/tasks/"+task+"/execute",{})}>Execute for review</button> <button onClick={()=>call("/tasks")}>Task register</button>
 <h2>Commercial intelligence</h2><button onClick={()=>call("/commercial-records",{kind:"opportunity",title:"Synthetic carrier",notes:"Demo opportunity"})}>Create opportunity</button> <button onClick={()=>call("/commercial-records")}>CRM register</button> <button onClick={()=>call("/target-score",{coverage_gap:80,fiber_proximity:90,public_safety:60,enterprise_demand:70})}>Score synthetic target</button>
 <h2>API evidence</h2><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{result}</pre></main>
}
