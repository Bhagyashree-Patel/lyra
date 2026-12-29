import { existsSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { zipSync } from "fflate";

// Only the public site ships a source archive. Never include databases, personal
// builds, credentials, node_modules, virtual environments or generated bundles.
if (process.env.NEXT_PUBLIC_LYRA_LOCAL !== "1" && process.env.LYRA_WORKSPACE !== "1") {
  const files = {};
  function add(name) {
    files["lyra/" + name] = readFileSync("../" + name);
  }
  function sources(dir, pattern) {
    for (const item of readdirSync("../" + dir, { withFileTypes: true })) {
      if (item.name.startsWith(".") || item.name === "__pycache__") continue;
      const name = dir + "/" + item.name;
      if (item.isDirectory()) sources(name, pattern);
      if (item.isFile() && pattern.test(name)) add(name);
    }
  }
  for (const name of [
    "compose.yaml", "LICENSE", "START.md", "server/.dockerignore", "server/Dockerfile",
    "server/pyproject.toml", "server/uv.lock", "server/.python-version",
    "client/Dockerfile", "client/.dockerignore", "client/package.json", "client/pnpm-lock.yaml",
    "client/pnpm-workspace.yaml", "client/tsconfig.json", "client/next.config.ts",
    "client/postcss.config.mjs", "client/scripts/package-local.mjs",
  ]) add(name);
  sources("server/app", /\.py$/);
  for (const dir of ["app", "components", "hooks", "lib"]) {
    sources("client/" + dir, /\.(ts|tsx|css|ico|svg)$/);
  }
  // Keep the public directory in the clean local Docker build.
  files["lyra/client/public/LICENSE.txt"] = files["lyra/LICENSE"];
  if (!existsSync("public")) throw Error("Run from the client folder");
  writeFileSync("public/lyra-local.zip", zipSync(files));
  writeFileSync("public/LICENSE.txt", files["lyra/LICENSE"]);
}
