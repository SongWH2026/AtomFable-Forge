import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const venvDir = path.join(root, ".venv");
const isWin = process.platform === "win32";
const pythonBin = path.join(
  venvDir,
  isWin ? "Scripts" : "bin",
  isWin ? "python.exe" : "python",
);
const pipBin = path.join(
  venvDir,
  isWin ? "Scripts" : "bin",
  isWin ? "pip.exe" : "pip",
);

function run(cmd, args, opts = {}) {
  const result = spawnSync(cmd, args, {
    stdio: "inherit",
    cwd: root,
    ...opts,
  });
  if (result.status !== 0) {
    process.exit(result.status ?? 1);
  }
}

function findSystemPython() {
  const candidates = isWin ? ["py", "python"] : ["python3", "python"];
  for (const cmd of candidates) {
    const probe = spawnSync(cmd, ["--version"], { encoding: "utf8" });
    if (probe.status === 0) return cmd;
  }
  console.error("Python 3 not found. Install Python 3.10+ and retry.");
  process.exit(1);
}

if (!fs.existsSync(pythonBin)) {
  const systemPython = findSystemPython();
  const venvArgs =
    systemPython === "py"
      ? ["-3", "-m", "venv", venvDir]
      : ["-m", "venv", venvDir];
  console.log("[genesis] Creating virtual environment...");
  run(systemPython, venvArgs);
}

console.log("[genesis] Installing Python dependencies...");
run(pipBin, ["install", "-r", "requirements.txt", "-q"]);
console.log("[genesis] Python environment ready.");
