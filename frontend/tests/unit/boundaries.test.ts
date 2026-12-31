import { execFileSync } from "node:child_process";
import { copyFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { afterAll, describe, expect, it } from "vitest";

const FRONTEND = fileURLToPath(new URL("../..", import.meta.url));
const DEPCRUISE = join(FRONTEND, "node_modules/.bin/depcruise");
const CONFIG = join(FRONTEND, ".dependency-cruiser.cjs");
const TSCONFIG = join(FRONTEND, "tsconfig.json");
const roots: string[] = [];

/** Writes a small tree of files, each a path and its text. Returns the tree's directory. */
function tree(files: Record<string, string>): string {
  const root = mkdtempSync(join(tmpdir(), "boundaries-"));
  roots.push(root);
  copyFileSync(CONFIG, join(root, ".dependency-cruiser.cjs"));
  copyFileSync(TSCONFIG, join(root, "tsconfig.json"));
  for (const [path, text] of Object.entries(files)) {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), text);
  }
  return root;
}

/** Runs the real rules on the tree. Returns the error lines, or none when it passes. */
function check(root: string): { passed: boolean; output: string } {
  try {
    const output = execFileSync(
      DEPCRUISE,
      ["--config", ".dependency-cruiser.cjs", "--output-type", "err", "."],
      { cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] },
    );
    return { passed: true, output };
  } catch (error) {
    const failure = error as { stdout?: string; stderr?: string };
    return { passed: false, output: `${failure.stdout ?? ""}${failure.stderr ?? ""}` };
  }
}

afterAll(() => {
  for (const root of roots) rmSync(root, { recursive: true, force: true });
});

describe("import rules", () => {
  it("passes a tree that follows the rules", () => {
    const root = tree({
      "app/page.ts": 'import { value } from "../features/a/index";\nexport const page = value;\n',
      "features/a/index.ts": 'export { value } from "./x";\n',
      "features/a/x.ts": 'import { util } from "../../lib/util";\nexport const value = util;\n',
      "lib/util.ts": "export const util = 1;\n",
    });

    expect(check(root).passed).toBe(true);
  });

  it.each([
    [
      "no-backwards-from-shared",
      "components/button.ts",
      'import { value } from "../features/a/index";\nexport const b = value;\n',
      { "features/a/index.ts": "export const value = 1;\n" },
    ],
    [
      "no-cross-feature",
      "features/a/x.ts",
      'import { value } from "../b/index";\nexport const x = value;\n',
      { "features/b/index.ts": "export const value = 1;\n" },
    ],
    [
      "app-through-feature-index",
      "app/page.ts",
      'import { value } from "../features/a/x";\nexport const page = value;\n',
      { "features/a/x.ts": "export const value = 1;\n" },
    ],
    [
      "no-own-index",
      "features/a/x.ts",
      'import { index } from "./index";\nexport const x = index;\n',
      { "features/a/index.ts": "export const index = 1;\n" },
    ],
    [
      "no-circular",
      "features/a/x.ts",
      'import { y } from "./y";\nexport const x = y;\n',
      { "features/a/y.ts": 'import { x } from "./x";\nexport const y = x;\n' },
    ],
    [
      "no-unresolved",
      "app/page.ts",
      'import { missing } from "./missing";\nexport const page = missing;\n',
      {},
    ],
  ])("fails when %s is broken and names the rule and the file", (rule, file, text, others) => {
    const root = tree({ [file]: text, ...others });

    const result = check(root);

    expect(result.passed).toBe(false);
    expect(result.output).toContain(rule);
    expect(result.output).toContain(file);
  });
});
