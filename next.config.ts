import type { NextConfig } from "next";
const config: NextConfig = {
 async rewrites(){return [{source:"/pilot-api/:path*",destination:(process.env.PILOT_API_ORIGIN || "http://127.0.0.1:8000") + "/:path*"}];}
};
export default config;
