import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { routing } from "@/lib/i18n/routing";

const directory = join(import.meta.dirname, "../../locales");
const files = readdirSync(directory);

/** Every text key of a translations object, as "Namespace.key". */
function keysOf(messages: object, prefix = ""): string[] {
  return Object.entries(messages)
    .flatMap(([key, value]) =>
      typeof value === "string" ? [prefix + key] : keysOf(value, `${prefix}${key}.`),
    )
    .sort();
}

function keysOfFile(file: string): string[] {
  return keysOf(JSON.parse(readFileSync(join(directory, file), "utf8")));
}

describe("translations", () => {
  it("have one file for each language of the routing", () => {
    const expected = routing.locales.map((locale) => `${locale}.json`);

    expect([...files].sort()).toEqual(expected.sort());
  });

  it.each(files)("%s has the same keys as the default language", (file) => {
    expect(keysOfFile(file)).toEqual(keysOfFile(`${routing.defaultLocale}.json`));
  });

  it("only routing.ts lists the languages", () => {
    const root = join(import.meta.dirname, "../..");
    const folders = ["app", "components", "features", "lib", "providers"];
    const files = folders.flatMap((folder) =>
      readdirSync(join(root, folder), { recursive: true, withFileTypes: true })
        .filter((entry) => entry.isFile())
        .map((entry) => join(entry.parentPath, entry.name)),
    );
    const listing = files.filter((path) => /locales:\s*\[/.test(readFileSync(path, "utf8")));

    expect(listing.map((path) => path.slice(root.length + 1))).toEqual(["lib/i18n/routing.ts"]);
  });

  it("finds a language file that lacks a key", () => {
    const folder = mkdtempSync(join(tmpdir(), "locales-"));
    try {
      writeFileSync(
        join(folder, "en.json"),
        JSON.stringify({ home: { title: "Home", body: "x" } }),
      );
      writeFileSync(join(folder, "es.json"), JSON.stringify({ home: { title: "Inicio" } }));

      const english = keysOf(JSON.parse(readFileSync(join(folder, "en.json"), "utf8")));
      const spanish = keysOf(JSON.parse(readFileSync(join(folder, "es.json"), "utf8")));

      expect(spanish).not.toEqual(english);
    } finally {
      rmSync(folder, { recursive: true, force: true });
    }
  });
});
