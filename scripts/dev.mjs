// `make dev`: starts the API and the web app, and stops both when either one ends or on Ctrl+C.
import { spawn } from "node:child_process";
import { setTimeout as sleep } from "node:timers/promises";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const GRACE_MS = 5000;

/**
 * Signals a command and everything it started: they share a process group.
 * Returns false when nothing of the group is left. Signal 0 only asks that.
 */
function signalGroup(child, signal) {
  try {
    process.kill(-child.pid, signal);
    return true;
  } catch {
    return false;
  }
}

async function stopGroups(children) {
  for (const child of children) signalGroup(child, "SIGTERM");

  const deadline = Date.now() + GRACE_MS;
  while (children.some((child) => signalGroup(child, 0))) {
    if (Date.now() > deadline) {
      for (const child of children) signalGroup(child, "SIGKILL");
      return;
    }
    await sleep(100);
  }
}

/**
 * Runs `{ name, command, args }` entries together. Resolves to 0 after Ctrl+C (or another stop
 * signal), and to 1 when one of them cannot start or ends on its own.
 */
export function runTogether(commands) {
  return new Promise((resolve) => {
    const children = [];
    let stopping = false;

    async function stop(failure) {
      if (stopping) return;
      stopping = true;
      await stopGroups(children);
      if (failure) console.error(`\ndev: ${failure}. Everything was stopped.`);
      resolve(failure ? 1 : 0);
    }

    for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"]) {
      process.on(signal, () => stop());
    }

    for (const { name, command, args } of commands) {
      // `detached` gives each command its own process group. Without a terminal to read from,
      // none of them is paused for reading it in the background.
      const child = spawn(command, args, {
        cwd: ROOT,
        detached: true,
        stdio: ["ignore", "inherit", "inherit"],
      });
      child.on("error", (error) => stop(`${name} could not start (${error.message})`));
      child.on("exit", (code, signal) => stop(`${name} stopped (${signal ?? `exit code ${code}`})`));
      children.push(child);
    }
  });
}

if (import.meta.main) {
  process.exitCode = await runTogether([
    {
      name: "the API",
      command: "uv",
      args: ["--directory", "backend", "run", "python", "-m", "job_helper.main"],
    },
    { name: "the web app", command: "pnpm", args: ["--dir", "frontend", "run", "dev"] },
  ]);
}
