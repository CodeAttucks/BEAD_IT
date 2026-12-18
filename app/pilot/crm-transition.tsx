"use client";
import {useState} from "react";
const stages:Record<string,string[]>={new:["qualified","lost"],qualified:["proposal","lost"],proposal:["negotiation","lost"],negotiation:["won","lost"]};
export default function CRMTransition({record,enabled,transition}:{record:Record<string,unknown>;enabled:boolean;transition:(body:{expected_stage:string;stage:string;reason:string})=>Promise<boolean>}){
 const current=String(record.stage??"");
 const choices=record.kind==="opportunity"?stages[current]??[]:[];
 const [stage,setStage]=useState("");const [reason,setReason]=useState("");const [busy,setBusy]=useState(false);const [message,setMessage]=useState("");
 if(!choices.length)return <span>—</span>;
 return <form onSubmit={async e=>{e.preventDefault();if(busy||!enabled||!choices.includes(stage)||!reason.trim())return;setBusy(true);setMessage("");try{if(await transition({expected_stage:current,stage,reason:reason.trim()})){setReason("");setStage("");setMessage("Saved");}else setMessage("Not saved. Reload register and verify authorization.");}catch{setMessage("Not saved. Reload register.");}finally{setBusy(false);}}}>
 <label>Next stage <select value={stage} onChange={e=>setStage(e.target.value)} required disabled={!enabled||busy}><option value="">Select</option>{choices.map(s=><option key={s}>{s}</option>)}</select></label>
 <label>Reason <input value={reason} onChange={e=>setReason(e.target.value)} maxLength={1000} required disabled={!enabled||busy}/></label>
 <button disabled={!enabled||busy||!stage||!reason.trim()}>Save stage</button><span role="status">{message}</span></form>;
}
