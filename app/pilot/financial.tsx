"use client";
import {useState} from "react";
const fields=[
 {key:"premises",label:"Serviceable premises",value:"10000",min:1,max:10000000,step:1},
 {key:"take_rate",label:"Take rate (%)",value:"45",min:0,max:100,step:0.0001},
 {key:"monthly_arpu",label:"Monthly revenue per subscriber ($)",value:"65",min:0,max:10000,step:0.01},
 {key:"annual_opex",label:"Annual operating costs ($)",value:"1800000",min:0,max:10000000000,step:0.01},
 {key:"capex",label:"Capital investment ($)",value:"15000000",min:0,max:10000000000,step:0.01},
 {key:"discount_rate",label:"Discount rate (%)",value:"8",min:0,max:100,step:0.0001},
 {key:"years",label:"Forecast years",value:"10",min:1,max:30,step:1}
] as const;
type Forecast={annual_revenue:string;annual_operating_surplus:string;npv:string;simple_payback_years:string|null;method:string};
const dollars=(v:string)=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:2}).format(Number(v));
export default function FinancialPanel({enabled,calculate}:{enabled:boolean;calculate:(body:object)=>Promise<Forecast|undefined>}){
 const [values,setValues]=useState<Record<string,string>>(Object.fromEntries(fields.map(f=>[f.key,f.value])));
 const [forecast,setForecast]=useState<Forecast|null>(null);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 return <section id="financial"><h2>Financial intelligence</h2><p>Illustrative investment assumptions. Calculations use the existing authenticated API; scenarios are not saved.</p>
 <form onSubmit={async e=>{e.preventDefault();if(!enabled||busy)return;setBusy(true);setForecast(null);setError("");try{const body=Object.fromEntries(fields.map(f=>[f.key,f.key==="take_rate"||f.key==="discount_rate"?(Number(values[f.key])/100).toFixed(6):f.step===1?Number(values[f.key]):values[f.key]]));const data=await calculate(body);if(data&&typeof data.annual_revenue==="string")setForecast(data);else setError("Calculation unavailable. Check sign-in, project access and inputs.");}catch{setError("Calculation unavailable.");}finally{setBusy(false);}}}>
 <div className="pilot-kpis">{fields.map(f=><label key={f.key}>{f.label}<input type="number" required min={f.min} max={f.max} step={f.step} value={values[f.key]} disabled={busy} onChange={e=>{setValues(v=>({...v,[f.key]:e.target.value}));setForecast(null);setError("");}}/></label>)}</div>
 <button disabled={!enabled||busy} type="submit">{busy?"Calculating…":"Calculate scenario"}</button></form>
 {!enabled&&<p>Sign in and select a project to calculate.</p>}{error&&<p role="alert">{error}</p>}
 {forecast&&<div aria-live="polite"><div className="pilot-kpis">{[["Annual revenue",dollars(forecast.annual_revenue)],["Annual operating surplus",dollars(forecast.annual_operating_surplus)],["Net present value",dollars(forecast.npv)],["Simple payback",forecast.simple_payback_years===null?"Not reached":forecast.simple_payback_years+" years"]].map(([label,value])=><div key={label}><small>{label}</small><strong>{value}</strong></div>)}</div><p>{forecast.method}. Not an investment guarantee.</p></div>}</section>;
}
