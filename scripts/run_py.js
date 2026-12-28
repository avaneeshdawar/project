// Runs a Python script using the backend virtualenv when available.
const { spawnSync } = require("child_process");
const path = require("path");
const fs = require("fs");

const root = path.resolve(__dirname, "..");
const isWin = process.platform === "win32";
const venvPy = isWin
  ? path.join(root, "backend", ".venv", "Scripts", "python.exe")
  : path.join(root, "backend", ".venv", "bin", "python");
const pythonBin = fs.existsSync(venvPy) ? venvPy : isWin ? "python" : "python3";

const args = process.argv.slice(2);
const res = spawnSync(pythonBin, args, { cwd: root, stdio: "inherit" });
process.exit(res.status || 0);
