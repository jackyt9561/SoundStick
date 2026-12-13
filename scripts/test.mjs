import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const python = path.join(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
if (!existsSync(python)) {
  console.error("Python environment missing. Run `npm run setup` first.");
  process.exit(1);
}
const result = spawnSync(python, ["-m", "pytest", "-q"], {
  cwd: path.join(root, "api"),
  stdio: "inherit",
  env: { ...process.env, PYTHONPATH: "." },
});
process.exit(result.status || 0);

