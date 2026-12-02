import { spawn } from "node:child_process";

const options = process.argv.slice(2).filter((argument) => argument !== "--strictPort");
const server = spawn("python", ["-m", "uvicorn", "app:app", ...options], { stdio: "inherit" });
for (const signal of ["SIGTERM", "SIGINT"]) {
  process.on(signal, () => server.kill(signal));
}
server.on("exit", (code) => { process.exitCode = code ?? 0; });
