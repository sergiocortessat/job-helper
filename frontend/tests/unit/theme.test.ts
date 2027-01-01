import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const root = join(import.meta.dirname, "../..");
const css = readFileSync(join(root, "app/globals.css"), "utf8");

// A colour is `--name: #light;` or `--name: light-dark(#light, #dark);`.
const HEX = "(#[0-9a-fA-F]{6})";
const COLOUR = new RegExp(
  `--([a-z-]+):\\s*(?:${HEX}|light-dark\\(\\s*${HEX},\\s*${HEX}\\s*\\))\\s*;`,
  "g",
);

const rootBlock = css.match(/:root \{([^}]*--background[^}]*)\}/)?.[1] ?? "";
const light: Record<string, string> = {};
const dark: Record<string, string> = {};
// A variable with one value has it in light and in dark, as in the browser.
for (const [, name, single, ofLight, ofDark] of rootBlock.matchAll(COLOUR)) {
  light[name] = (single ?? ofLight).toLowerCase();
  dark[name] = (single ?? ofDark).toLowerCase();
}

/** The values of docs/DESIGN.md, "Colours". Each role uses one variable. */
const designLight: Record<string, string> = {
  background: "#f4f4f2",
  card: "#ffffff",
  foreground: "#15151a",
  "muted-foreground": "#5a5a64",
  border: "#d6d6d0",
  input: "#83837d",
  header: "#ffe45c",
  "header-foreground": "#15151a",
  "header-border": "#15151a",
  "header-selected": "#15151a",
  "header-selected-foreground": "#ffffff",
  highlight: "#ffe45c",
  "highlight-foreground": "#15151a",
  primary: "#15151a",
  "primary-foreground": "#ffffff",
  warning: "#8f3a00",
  accent: "#e8e8e2",
  muted: "#efefeb",
  destructive: "#b3261e",
};
const designDark: Record<string, string> = {
  background: "#121216",
  card: "#1e1e24",
  foreground: "#f6f5f0",
  "muted-foreground": "#b3b2bc",
  border: "#34343d",
  input: "#7a7a86",
  header: "#121216",
  "header-foreground": "#f6f5f0",
  "header-border": "#7a7a86",
  "header-selected": "#ffe45c",
  "header-selected-foreground": "#15151a",
  highlight: "#ffe45c",
  "highlight-foreground": "#15151a",
  primary: "#f6f5f0",
  "primary-foreground": "#15151a",
  warning: "#f6b777",
  accent: "#2e2e37",
  muted: "#2e2e37",
  destructive: "#ffb4ab",
};

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = Number.parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

// Text pairs need 4.5:1; control borders and the focus outline need 3:1 (WCAG 2.2 AA).
const textPairs: [string, string][] = [
  ["foreground", "background"],
  ["foreground", "card"],
  ["muted-foreground", "background"],
  ["muted-foreground", "card"],
  ["muted-foreground", "muted"],
  ["header-foreground", "header"],
  ["header-selected-foreground", "header-selected"],
  ["highlight-foreground", "highlight"],
  ["primary-foreground", "primary"],
  ["card", "primary"],
  ["warning", "card"],
  ["warning", "background"],
  ["destructive", "card"],
  ["destructive", "background"],
  ["foreground", "accent"],
];
const borderPairs: [string, string][] = [
  ["input", "card"],
  ["input", "background"],
  ["header-border", "header"],
  ["foreground", "card"],
  ["foreground", "background"],
];

describe("colours of docs/DESIGN.md", () => {
  it.each(Object.keys(designLight))("%s has the designed value in light", (role) => {
    expect(light[role]).toBe(designLight[role]);
  });

  it.each(Object.keys(designDark))("%s has the designed value in dark", (role) => {
    expect(dark[role]).toBe(designDark[role]);
  });

  it("gives the error colour its own light and dark values with text", () => {
    expect(light.destructive).toBe("#b3261e");
    expect(dark.destructive).toBe("#ffb4ab");
  });

  it("follows the system setting unless a theme is chosen, with no .dark class", () => {
    expect(rootBlock).toContain("color-scheme: light dark;");
    expect(css).toMatch(/:root\[data-theme="light"\] \{\s*color-scheme: light;\s*\}/);
    expect(css).toMatch(/:root\[data-theme="dark"\] \{\s*color-scheme: dark;\s*\}/);
    expect(css).not.toMatch(/\.dark\b/);
  });

  it("writes the dark colours once, in light-dark()", () => {
    const outsideRoot = css.replace(rootBlock, "");
    expect(outsideRoot).not.toMatch(/#[0-9a-fA-F]{3,8}\b/);
  });

  it("makes the dark: prefix follow the same choice", () => {
    expect(css).toMatch(/@custom-variant dark \{/);
    expect(css).toContain('[data-theme="dark"] *');
    expect(css).toContain("@media (prefers-color-scheme: dark)");
    expect(css).toContain(':root:not([data-theme="light"])');
  });
});

describe("contrast", () => {
  for (const [scheme, palette] of [
    ["light", light],
    ["dark", dark],
  ] as const) {
    it.each(textPairs)(`${scheme}: %s on %s is at least 4.5:1`, (text, ground) => {
      expect(contrast(palette[text], palette[ground])).toBeGreaterThanOrEqual(4.5);
    });

    it.each(borderPairs)(`${scheme}: %s on %s is at least 3:1`, (part, ground) => {
      expect(contrast(palette[part], palette[ground])).toBeGreaterThanOrEqual(3);
    });
  }
});

describe("no colour outside the stylesheet", () => {
  it("writes no hex value in the components, features, lib, providers or app TSX", () => {
    const offenders: string[] = [];
    for (const folder of ["app", "components", "features", "lib", "providers"]) {
      const files = readdirSync(join(root, folder), { recursive: true, withFileTypes: true });
      for (const entry of files) {
        const path = join(entry.parentPath, entry.name);
        if (!entry.isFile() || !/\.(tsx?|jsx?)$/.test(entry.name)) continue;
        if (path.includes("/generated/") || entry.name.endsWith(".css")) continue;
        if (/#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b/.test(readFileSync(path, "utf8"))) {
          offenders.push(path);
        }
      }
    }
    expect(offenders).toEqual([]);
  });
});

describe("sizes and radii of docs/DESIGN.md", () => {
  // Tokens are in rem; DESIGN.md is in px, with a root size of 16 px.
  const phoneBlock = css.slice(0, css.indexOf("@media (width >= 64rem)"));
  const desktopBlock = css.slice(css.indexOf("@media (width >= 64rem)"));
  const remIn = (block: string, token: string) => {
    const match = block.match(new RegExp(`--${token}:\\s*([\\d.]+)rem`));
    return match ? Number(match[1]) * 16 : undefined;
  };

  it.each([
    ["surface", 22],
    ["row", 18],
    ["control", 12],
    ["score-large", 16],
    ["score-small", 12],
    ["chip", 8],
  ])("radius %s is %s px", (token, px) => {
    expect(remIn(css, `radius-${token}`)).toBe(px);
  });

  it.each([
    ["page-title-size", 31, 40],
    ["offer-title-size", 25, 32],
    ["offer-text-size", 18, 19],
  ])("%s is the phone and desktop size of DESIGN.md", (token, phone, desktop) => {
    expect(remIn(phoneBlock, token)).toBe(phone);
    expect(remIn(desktopBlock, token)).toBe(desktop);
  });

  it.each([
    ["text-form-heading", 20],
    ["text-offer-heading", 17],
  ])("%s is %s px on phone and desktop", (token, px) => {
    expect(remIn(css, token)).toBe(px);
  });
});
