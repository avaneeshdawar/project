// Cross-platform launcher: starts FastAPI backend and Vite frontend together.
const { spawn } = require("child_process");
const path = require("path");
const fs = require("fs");

const root = path.resolve(__dirname, "..");
const isWin = process.platform === "win32";
const venvPy = isWin
  ? path.join(root, "backend", ".venv", "Scripts", "python.exe")
  : path.join(root, "backend", ".venv", "bin", "python");

const pythonBin = fs.existsSync(venvPy) ? venvPy : isWin ? "python" : "python3";

console.log("[CivicDesk] Starting FastAPI on http://127.0.0.1:8000 ...");
const api = spawn(
  pythonBin,
  ["-m", "uvicorn", "app.main:app", "--reload", "--port", "8000", "--host", "127.0.0.1"],
  {
    cwd: path.join(root, "backend"),
    stdio: "inherit",
    env: { ...process.env },
  }
);

console.log("[CivicDesk] Starting Vite frontend on http://localhost:5173 ...");
const web = spawn(isWin ? "npm.cmd" : "npm", ["--prefix", "frontend", "run", "dev"], {
  cwd: root,
  stdio: "inherit",
  shell: isWin,
});

function shutdown() {
  try { api.kill(); } catch {}
  try { web.kill(); } catch {}
  process.exit(0);
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
api.on("exit", (code) => {
  if (code && code !== 0) console.error(`[CivicDesk] Backend exited with code ${code}`);
});
