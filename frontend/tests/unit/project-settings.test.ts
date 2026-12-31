import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const root = join(import.meta.dirname, "../..");
const read = (path: string) => readFileSync(join(root, path), "utf8");

const packageJson = JSON.parse(read("package.json"));
const scripts: Record<string, string> = packageJson.scripts;
const dependencies: Record<string, string> = {
  ...packageJson.dependencies,
  ...packageJson.devDependencies,
};

/** Every file under the given folders of the web app, by its path. */
function sourceFiles(folders: string[]): string[] {
  return folders.flatMap((folder) =>
    readdirSync(join(root, folder), { recursive: true, withFileTypes: true })
      .filter((entry) => entry.isFile())
      .map((entry) => join(entry.parentPath, entry.name)),
  );
}

const sourceFolders = ["app", "components", "features", "lib", "providers"];

describe("web app settings", () => {
  it("turns Next.js telemetry off in every script that runs Next.js", () => {
    const nextScripts = Object.values(scripts).filter((command) => command.includes("next "));

    expect(nextScripts.length).toBeGreaterThan(0);
    for (const command of nextScripts) {
      expect(command).toContain("NEXT_TELEMETRY_DISABLED=1");
    }
  });

  it("serves on localhost port 3100 and resolves IPv4 first", () => {
    expect(scripts.dev).toContain("--port 3100");
    expect(scripts.dev).toContain("--hostname localhost");
    expect(scripts.dev).toContain("--dns-result-order=ipv4first");
  });

  it("forwards nothing to the API", () => {
    const config = read("next.config.ts");
    const routeHandlers = sourceFiles(["app"]).filter((path) =>
      /[\\/]route\.(ts|tsx|js|mjs)$/.test(path),
    );

    expect(config).not.toMatch(/rewrites|redirects/);
    expect(routeHandlers).toEqual([]);
  });

  it("loads fonts only in the root layout", () => {
    const fontLoaders = sourceFiles(sourceFolders).filter((path) =>
      readFileSync(path, "utf8").includes("next/font"),
    );

    expect(fontLoaders).toEqual([join(root, "app/[locale]/layout.tsx")]);
  });

  it("type checks in strict mode", () => {
    const tsconfig = JSON.parse(read("tsconfig.json"));

    expect(tsconfig.compilerOptions.strict).toBe(true);
  });

  it("pins exact versions in package.json", () => {
    const ranges = Object.entries(dependencies).filter(([, version]) =>
      /^[\^~>< *]|latest/.test(version),
    );

    expect(ranges).toEqual([]);
  });
});
