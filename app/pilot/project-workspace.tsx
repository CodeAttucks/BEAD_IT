"use client";
import {useEffect,useRef,useState} from "react";
type Project={id:string;name:string};
const isProject=(v:unknown):v is Project=>{
 if(!v||typeof v!=="object")return false;
 const p=v as Partial<Project>;
 return typeof p.name==="string"&&typeof p.id==="string"&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(p.id);
};
export default function ProjectWorkspace({selected,canCreate,onSelect}:{selected:string;canCreate:boolean;onSelect:(id:string)=>void}){
 const [projects,setProjects]=useState<Project[]|null>(null);
 const [name,setName]=useState("");
 const [notice,setNotice]=useState("");
 const [busy,setBusy]=useState(false);
 const active=useRef(false),inFlight=useRef(false);
 useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
 async function request(create:boolean){
  if(inFlight.current||(create&&(!canCreate||!name.trim())))return;
  inFlight.current=true;setBusy(true);setNotice("");
  try{
   const r=await fetch("/api/pilot-session",{method:"POST",headers:{"Content-Type":"application/json"},cache:"no-store",body:JSON.stringify(create?{action:"create-project",name:name.trim()}:{action:"api",path:"/projects"})});
   const data=await r.json();
   if(!active.current)return;
   if(!r.ok){
    if(r.status===401)setProjects(null);
    setNotice(r.status===401?"Session expired. Sign in again.":r.status===403?"Not authorized.":"Project request failed. Load your projects before retrying.");
    return;
   }
   if(create){
    if(r.status!==201||!isProject(data))throw Error("Invalid project response");
    const created={id:data.id,name:data.name};
    setProjects(old=>[...(old??[]).filter(p=>p.id!==created.id),created]);
    setName("");onSelect(created.id);setNotice("Project created and selected. Load my projects to refresh the list.");
   }else{
    if(!Array.isArray(data)||!data.every(isProject))throw Error("Invalid project list");
    setProjects(data.map(({id,name})=>({id,name})));
    setNotice(data.length?"Projects loaded.":"No projects found for this tenant.");
   }
  }catch{if(active.current)setNotice("Project request failed. Load your projects before retrying.");}
  finally{inFlight.current=false;if(active.current)setBusy(false);}
 }
 return <section aria-label="Project workspace" style={{border:"1px solid #d5e1e5",borderRadius:8,padding:12,margin:"12px 0"}}>
  <h2>Project workspace</h2>
  <button disabled={busy} onClick={()=>void request(false)}>Load my projects</button>{" "}
  <label>Loaded projects <select value={projects?.some(p=>p.id===selected)?selected:""} disabled={busy||!projects?.length} onChange={e=>{if(e.target.value)onSelect(e.target.value);}}><option value="">Select a project</option>{projects?.map(p=><option value={p.id} key={p.id}>{p.name}</option>)}</select></label>
  {canCreate&&<form onSubmit={e=>{e.preventDefault();void request(true);}}><label>New synthetic project name <input maxLength={200} required value={name} onChange={e=>setName(e.target.value)} /></label>{" "}<button type="submit" disabled={busy||!name.trim()}>Create synthetic project</button></form>}
  <p role="status">{busy?"Working…":notice}</p>
 </section>;
}
