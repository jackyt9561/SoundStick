import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const isWin = process.platform === "win32";
const venvPython = path.join(root, ".venv", isWin ? "Scripts/python.exe" : "bin/python");

function run(command, args, options = {}) {
  console.log(`\n$ ${command} ${args.join(" ")}`);
  const result = spawnSync(command, args, {
    cwd: options.cwd || root,
    stdio: "inherit",
    env: { ...process.env, ...(options.env || {}) },
    shell: options.shell || false,
  });
  if (result.status !== 0) {
    console.error(`Command failed with exit code ${result.status ?? "?"}`);
    process.exit(result.status || 1);
  }
}

function findPython() {
  if (process.env.PYTHON) return { command: process.env.PYTHON, args: [] };
  if (isWin) {
    const probe = spawnSync("py", ["-3.11", "--version"], { stdio: "ignore" });
    if (probe.status === 0) return { command: "py", args: ["-3.11"] };
  }
  for (const candidate of ["python3.11", "python3", "python"]) {
    const probe = spawnSync(candidate, ["--version"], { stdio: "ignore" });
    if (probe.status === 0) return { command: candidate, args: [] };
  }
  console.error("Python 3.11+ was not found. Install it and re-run `npm run setup`.");
  process.exit(1);
}

if (!existsSync(path.join(root, ".env"))) {
  copyFileSync(path.join(root, ".env.example"), path.join(root, ".env"));
  console.log("Created .env from .env.example (zero-key demo mode).");
}

if (!existsSync(venvPython)) {
  const python = findPython();
  run(python.command, [...python.args, "-m", "venv", path.join(root, ".venv")]);
}

run(venvPython, ["-m", "pip", "install", "-r", path.join(root, "api", "requirements.txt")]);
run(
  isWin ? "cmd.exe" : "npm",
  isWin ? ["/d", "/s", "/c", "npm install --no-audit --no-fund"] : ["install", "--no-audit", "--no-fund"],
  { cwd: path.join(root, "web") },
);

console.log("\nSetup complete. Run `npm run dev` and open http://localhost:3000");
