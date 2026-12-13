import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const python = path.join(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const result = spawnSync(python, [path.join(root, "scripts", "e2e_smoke.py")], {
  cwd: root,
  stdio: "inherit",
  env: { ...process.env, PYTHONPATH: "api" },
});
process.exit(result.status || 0);

