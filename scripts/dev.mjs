import { spawn, spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const isWin = process.platform === "win32";
const venvPython = path.join(root, ".venv", isWin ? "Scripts/python.exe" : "bin/python");
const webDir = path.join(root, "web");

function loadEnv(file) {
  if (!existsSync(file)) return;
  for (const line of readFileSync(file, "utf8").split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;
    const index = trimmed.indexOf("=");
    if (index < 1) continue;
    const key = trimmed.slice(0, index).trim();
    let value = trimmed.slice(index + 1).trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    if (process.env[key] === undefined) process.env[key] = value;
  }
}

loadEnv(path.join(root, ".env"));

if (!existsSync(venvPython) || !existsSync(path.join(webDir, "node_modules"))) {
  console.log("First run detected — installing dependencies. This can take a few minutes…");
  const setup = spawnSync(process.execPath, [path.join(root, "scripts", "setup.mjs")], {
    cwd: root,
    stdio: "inherit",
    env: process.env,
  });
  if (setup.status !== 0) process.exit(setup.status || 1);
}

const children = [];
let shuttingDown = false;

function start(command, args, options) {
  console.log(`$ ${command} ${args.join(" ")}`);
  const child = spawn(command, args, {
    cwd: options?.cwd || root,
    stdio: "inherit",
    env: { ...process.env, ...(options?.env || {}) },
    shell: options?.shell || false,
  });
  children.push(child);
  child.on("exit", (code) => {
    if (!shuttingDown) {
      console.error(`\nA service stopped (exit ${code ?? "?"}). Shutting down the other service…`);
      shutdown(code || 1);
    }
  });
  child.on("error", (error) => {
    console.error(`Could not start ${command}: ${error.message}`);
    shutdown(1);
  });
  return child;
}

function stopChild(child) {
  if (!child || child.killed) return;
  if (isWin) {
    spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore" });
  } else {
    child.kill("SIGTERM");
  }
}

function shutdown(code = 0) {
  if (shuttingDown) return;
  shuttingDown = true;
  for (const child of children) stopChild(child);
  setTimeout(() => process.exit(code), 400);
}

process.on("SIGINT", () => shutdown(0));
process.on("SIGTERM", () => shutdown(0));

const lan = Object.values(os.networkInterfaces())
  .flat()
  .find((item) => item && item.family === "IPv4" && !item.internal)?.address;

console.log(`
┌─────────────────────────────────────────────┐
│  SoundStick dev                             │
│  Web   http://localhost:3000                │
│  API   http://127.0.0.1:8000/docs           │
${lan ? `│  Phone http://${lan}:3000`.padEnd(46) + "│\n" : ""}└─────────────────────────────────────────────┘
Mock AI: ${process.env.MOCK_AI ?? "true"} · Search: ${process.env.SEARCH_MODE ?? "mock"}
`);

start(venvPython, ["-m", "uvicorn", "app.main:app", "--app-dir", "api", "--host", "127.0.0.1", "--port", "8000"], {
  env: { PYTHONPATH: "api" },
});
start(isWin ? "cmd.exe" : "npm", isWin ? ["/d", "/s", "/c", "npm run dev"] : ["run", "dev"], {
  cwd: webDir,
});
