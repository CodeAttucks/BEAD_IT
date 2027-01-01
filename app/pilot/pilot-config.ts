// This value is deliberately baked into both the browser bundle and server build.
// It is not inferred from an untrusted Host or forwarded header.
// Only canonical HTTPS (default HTTPS port or the reserved Kiri TLS port) is accepted.
export function validatePilotOrigin(value:string):string{
 if(value==="http://localhost:3000")return value;
 const parsed=new URL(value);
 if(parsed.protocol!=="https:"||parsed.origin!==value||parsed.username||parsed.password||(parsed.port!==""&&parsed.port!=="9443")||!parsed.hostname.includes("."))throw Error("Pilot origin must be an exact HTTPS origin");
 return value;
}
export const pilotOrigin=validatePilotOrigin(process.env.NEXT_PUBLIC_PILOT_ORIGIN||"http://localhost:3000");
