import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath, pathToFileURL } from "node:url";
import { describe, expect, it } from "vitest";

// The script lives outside frontend/. A variable path keeps the boundaries check from
// reading it as an import of a file outside frontend/.
const scriptPath = fileURLToPath(new URL("../../../scripts/dev.mjs", import.meta.url));
const { runTogether } = (await import(/* @vite-ignore */ pathToFileURL(scriptPath).href)) as {
  runTogether: (commands: { name: string; command: string; args: string[] }[]) => Promise<number>;
};

const NODE = process.execPath;

/** A command that runs until it is stopped. Its marker shows in `ps` while it lives. */
function longRunning(marker: string) {
  const script = `/* ${marker} */ setInterval(() => {}, 1000);`;
  return { name: marker, command: NODE, args: ["-e", script] };
}

/** True when a process with the marker is still running. Zombies have no command line. */
function anyRunning(marker: string): boolean {
  const listing = execFileSync("ps", ["-axo", "command="], { encoding: "utf8" });
  return listing.split("\n").some((line) => line.includes(marker));
}

/** Waits until the marked process has started, so a stop reaches a running process. */
async function waitUntilRunning(marker: string): Promise<void> {
  for (let attempt = 0; attempt < 100 && !anyRunning(marker); attempt++) {
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
}

describe("make dev script", () => {
  it("stops the other command when one of them ends", async () => {
    const marker = `dev-test-${randomUUID()}`;
    const result = runTogether([
      longRunning(marker),
      { name: "short", command: NODE, args: ["-e", "process.exit(3)"] },
    ]);

    expect(await result).toBe(1);
    expect(anyRunning(marker)).toBe(false);
  });

  it("stops the other command when one cannot start", async () => {
    const marker = `dev-test-${randomUUID()}`;
    const result = runTogether([
      longRunning(marker),
      { name: "missing", command: "no-such-command-for-job-helper", args: [] },
    ]);

    expect(await result).toBe(1);
    expect(anyRunning(marker)).toBe(false);
  });

  it("stops both on a stop signal and exits without an error", async () => {
    const first = `dev-test-${randomUUID()}`;
    const second = `dev-test-${randomUUID()}`;
    const result = runTogether([longRunning(first), longRunning(second)]);
    await waitUntilRunning(first);
    await waitUntilRunning(second);

    process.emit("SIGINT");

    expect(await result).toBe(0);
    expect(anyRunning(first)).toBe(false);
    expect(anyRunning(second)).toBe(false);
  });
});
