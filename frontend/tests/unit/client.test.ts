import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, relative } from "node:path";
import { createClient } from "@hey-api/openapi-ts";
import { afterAll, describe, expect, it } from "vitest";
import config from "../../openapi-ts.config";

const committed = join(import.meta.dirname, "../../lib/api/generated");
const fresh = mkdtempSync(join(tmpdir(), "api-client-"));

afterAll(() => rmSync(fresh, { recursive: true, force: true }));

/** The content of every file in a folder, by its path inside the folder. */
function filesOf(folder: string): Record<string, string> {
  return Object.fromEntries(
    readdirSync(folder, { recursive: true, withFileTypes: true })
      .filter((entry) => entry.isFile())
      .map((entry) => join(entry.parentPath, entry.name))
      .map((path) => [relative(folder, path), readFileSync(path, "utf8")]),
  );
}

describe("generated API client", () => {
  it("matches backend/openapi.json", { timeout: 60_000 }, async () => {
    // The same settings as `make client`, but written to a temporary folder.
    await createClient({
      ...(await config),
      output: fresh,
      logs: { level: "silent", file: false },
    });

    expect(
      filesOf(committed),
      "The client is out of date. Run `make client` and commit the result.",
    ).toEqual(filesOf(fresh));
  });
});
