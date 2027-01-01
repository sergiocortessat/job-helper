// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// lib/theme.ts keeps the choice of the page in memory, so each test loads a fresh copy.
async function loadTheme() {
  vi.resetModules();
  return import("@/lib/theme");
}

/** Runs the inline script of the <head>, as the browser does before the first paint. */
function runThemeScript(script: string) {
  new Function(script)();
}

const html = () => document.documentElement;

beforeEach(() => {
  localStorage.clear();
  html().removeAttribute("data-theme");
});

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  html().removeAttribute("data-theme");
});

describe("the stored choice", () => {
  // Each case: what is stored, and the choice the app must show.
  const cases: [string, string | null, "system" | "light" | "dark"][] = [
    ["nothing is stored", null, "system"],
    ["light is stored", "light", "light"],
    ["dark is stored", "dark", "dark"],
    ["a wrong value is stored", "blue", "system"],
    ["an empty value is stored", "", "system"],
  ];

  for (const [name, stored, expected] of cases) {
    it(`getTheme gives ${expected} when ${name}`, async () => {
      if (stored !== null) localStorage.setItem("theme", stored);
      const { getTheme } = await loadTheme();
      expect(getTheme()).toBe(expected);
    });

    it(`the script in the head sets data-theme for the same case: ${name}`, () => {
      if (stored !== null) localStorage.setItem("theme", stored);
      return loadTheme().then(({ THEME_SCRIPT }) => {
        runThemeScript(THEME_SCRIPT);
        // Only light and dark are written to <html>; System has no attribute.
        const expectedAttribute = expected === "system" ? null : expected;
        expect(html().getAttribute("data-theme")).toBe(expectedAttribute);
      });
    });
  }

  it("getTheme falls back to System when the storage throws on read, with no error", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("storage blocked");
    });
    const { getTheme } = await loadTheme();
    expect(() => getTheme()).not.toThrow();
    expect(getTheme()).toBe("system");
  });

  it("the script does not throw when the storage throws on read", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("storage blocked");
    });
    const { THEME_SCRIPT } = await loadTheme();
    expect(() => runThemeScript(THEME_SCRIPT)).not.toThrow();
    expect(html().hasAttribute("data-theme")).toBe(false);
  });

  it("a value stored by another tab does not change getTheme until the module is loaded again", async () => {
    const first = await loadTheme();
    expect(first.getTheme()).toBe("system");
    localStorage.setItem("theme", "dark");
    expect(first.getTheme()).toBe("system");
    const reloaded = await loadTheme();
    expect(reloaded.getTheme()).toBe("dark");
  });

  it("the choice is kept in memory after a write that the storage refuses", async () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("quota exceeded");
    });
    const { getTheme, setTheme } = await loadTheme();
    expect(() => setTheme("dark")).not.toThrow();
    expect(getTheme()).toBe("dark");
    expect(html().getAttribute("data-theme")).toBe("dark");
    expect(localStorage.getItem("theme")).toBeNull();
  });
});

describe("setTheme", () => {
  it("stores light and dark under the key theme", async () => {
    const { setTheme } = await loadTheme();
    setTheme("light");
    expect(localStorage.getItem("theme")).toBe("light");
    setTheme("dark");
    expect(localStorage.getItem("theme")).toBe("dark");
  });

  it("removes the stored value for System, so the next load is System", async () => {
    localStorage.setItem("theme", "dark");
    const { setTheme } = await loadTheme();
    setTheme("system");
    expect(localStorage.getItem("theme")).toBeNull();
    expect(html().hasAttribute("data-theme")).toBe(false);
  });

  it("notifies the listeners, and none after unsubscribing", async () => {
    const { setTheme, subscribeTheme } = await loadTheme();
    const listener = vi.fn();
    const unsubscribe = subscribeTheme(listener);
    setTheme("light");
    expect(listener).toHaveBeenCalledTimes(1);
    unsubscribe();
    setTheme("dark");
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("never sends the choice to the API", async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    const { setTheme } = await loadTheme();
    setTheme("dark");
    setTheme("light");
    setTheme("system");
    expect(fetchSpy).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});

describe("applyTheme", () => {
  it("sets data-theme for light and dark, and removes it for System", async () => {
    const { applyTheme } = await loadTheme();
    applyTheme("light");
    expect(html().getAttribute("data-theme")).toBe("light");
    applyTheme("dark");
    expect(html().getAttribute("data-theme")).toBe("dark");
    applyTheme("system");
    expect(html().hasAttribute("data-theme")).toBe(false);
  });
});
