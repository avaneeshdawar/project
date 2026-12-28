// Runs backend pytest suite and frontend production build.
const { spawnSync } = require("child_process");
const path = require("path");
const fs = require("fs");

const root = path.resolve(__dirname, "..");
const isWin = process.platform === "win32";
const venvPy = isWin
  ? path.join(root, "backend", ".venv", "Scripts", "python.exe")
  : path.join(root, "backend", ".venv", "bin", "python");
const pythonBin = fs.existsSync(venvPy) ? venvPy : isWin ? "python" : "python3";

function run(cmd, args, opts = {}) {
  console.log(`\n> ${cmd} ${args.join(" ")}`);
  const res = spawnSync(cmd, args, { cwd: root, stdio: "inherit", shell: isWin && cmd.endsWith(".cmd"), ...opts });
  if (res.status !== 0) process.exit(res.status || 1);
}

run(pythonBin, ["-m", "pytest", path.join("backend", "tests", "test_civicdesk.py"), "-v"]);
run(isWin ? "npm.cmd" : "npm", ["--prefix", "frontend", "run", "build"]);
console.log("\n[CivicDesk] Checks passed: pytest + frontend build.");
