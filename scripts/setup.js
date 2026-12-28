// One-command setup: Python venv, backend deps, frontend deps, DB init, and sample seed.
const { spawnSync } = require("child_process");
const path = require("path");
const fs = require("fs");

const root = path.resolve(__dirname, "..");
const isWin = process.platform === "win32";
const sysPy = isWin ? "python" : "python3";
const venvDir = path.join(root, "backend", ".venv");
const venvPy = isWin
  ? path.join(venvDir, "Scripts", "python.exe")
  : path.join(venvDir, "bin", "python");

function run(cmd, args, opts = {}) {
  console.log(`\n> ${cmd} ${args.join(" ")}`);
  const res = spawnSync(cmd, args, { cwd: root, stdio: "inherit", shell: isWin && cmd.endsWith(".cmd"), ...opts });
  if (res.status !== 0) {
    process.exit(res.status || 1);
  }
}

if (!fs.existsSync(venvPy)) {
  run(sysPy, ["-m", "venv", venvDir]);
}
run(venvPy, ["-m", "pip", "install", "-r", path.join("backend", "requirements.txt")]);
run(isWin ? "npm.cmd" : "npm", ["--prefix", "frontend", "install"]);
run(venvPy, [path.join("backend", "seed.py")]);
console.log("\n[CivicDesk] Setup complete! Run `npm run dev` to launch.");
