import type { NextConfig } from "next";

const local = process.env.NEXT_PUBLIC_LYRA_LOCAL === "1";
const workspace = process.env.LYRA_WORKSPACE === "1";
const config: NextConfig = {
  // The public export has no workspace, and local installations have no account pages.
  pageExtensions: local ? ["web.tsx", "tsx"] :
    workspace ? ["web.tsx", "account.tsx", "tsx"] : ["web.tsx"],
  ...(local ? { output: "standalone" } : workspace ? {} : { output: "export", trailingSlash: true }),
};
export default config;
