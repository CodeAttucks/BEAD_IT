import http from "node:http";
const token="synthetic-fixture-token-not-a-real-credential";
const send=(res,status,data)=>{res.writeHead(status,{"Content-Type":"application/json"});res.end(JSON.stringify(data));};
http.createServer(async(req,res)=>{
 if(req.method!=="POST"||req.url!=="/realms/beadit/protocol/openid-connect/token")return send(res,404,{});
 let body="";for await(const chunk of req)body+=chunk;
 const p=new URLSearchParams(body);
 if((process.env.FIXTURE_EXPECTED_REDIRECT&&p.get("redirect_uri")!==process.env.FIXTURE_EXPECTED_REDIRECT)||p.get("client_id")!=="beadit-pilot"||p.get("code_verifier")!=="a".repeat(43)||!["valid","short"].includes(p.get("code")))return send(res,400,{error:"invalid_grant"});
 send(res,200,{access_token:token,expires_in:p.get("code")==="short"?1:60});
}).listen(18080,"127.0.0.1");
http.createServer((req,res)=>{
 if(req.headers.authorization!=="Bearer "+token)return send(res,401,{});
 if(req.url.endsWith("/tasks"))return send(res,200,[{id:"synthetic-task"}]);
 if(req.url.endsWith("/recommendations"))return send(res,403,{detail:"private fixture detail"});
 return send(res,401,{});
}).listen(18000,"127.0.0.1");
