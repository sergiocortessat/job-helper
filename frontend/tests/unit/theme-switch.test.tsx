// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// The choice is kept in memory by lib/theme.ts, so each test loads the app again from a fresh
// module registry. React and the testing library are loaded the same way, so they match.
async function freshApp() {
  vi.resetModules();
  const [testing, userEvent, intl, server, react, switchModule, messages] = await Promise.all([
    import("@testing-library/react"),
    import("@testing-library/user-event"),
    import("next-intl"),
    import("react-dom/server"),
    import("react"),
    import("@/components/layout/theme-switch"),
    import("../../locales/en.json", { with: { type: "json" } }),
  ]);
  const tree = () => (
    <intl.NextIntlClientProvider locale="en" messages={messages.default} timeZone="UTC">
      <switchModule.ThemeSwitch />
    </intl.NextIntlClientProvider>
  );
  unmountAll = testing.cleanup;
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  return { ...testing, userEvent: userEvent.default, react, server, tree };
}

let unmountAll: () => void = () => {};

const button = (name = /^Theme:/) => screen.getByRole("button", { name });
let screen: typeof import("@testing-library/react").screen;

// Lucide gives each icon a class such as `lucide-moon`, and a tick the class `lucide-check`.
const hasIcon = (element: Element, icon: string) =>
  element.querySelector(`svg.lucide-${icon}`) !== null;

beforeEach(() => {
  localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
  // Base UI positions the menu with a size observer, which jsdom lacks.
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
});

describe("theme switch", () => {
  it("shows System as the default when nothing is stored", async () => {
    const app = await freshApp();
    screen = app.screen;
    app.render(app.tree());
    expect(button().getAttribute("aria-label")).toBe("Theme: System");
    expect(hasIcon(button(), "sun-moon")).toBe(true);
    expect(document.documentElement.hasAttribute("data-theme")).toBe(false);
  });

  it("chooses Dark: the colours, the name and the icon of the button change, and the menu marks Dark only", async () => {
    const app = await freshApp();
    screen = app.screen;
    app.render(app.tree());
    const user = app.userEvent.setup();

    await user.click(button());
    await user.click(await screen.findByRole("menuitemradio", { name: "Dark" }));

    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(button().getAttribute("aria-label")).toBe("Theme: Dark");
    expect(hasIcon(button(), "moon")).toBe(true);
    expect(localStorage.getItem("theme")).toBe("dark");
    // The menu closes after a choice.
    await vi.waitFor(() => expect(button().getAttribute("aria-expanded")).toBe("false"));

    // The next opening marks only the chosen option.
    await user.click(button());
    const checked = async (name: string) =>
      (await screen.findByRole("menuitemradio", { name })).getAttribute("aria-checked");
    expect(await checked("Dark")).toBe("true");
    expect(await checked("Light")).toBe("false");
    expect(await checked("System")).toBe("false");

    // Each option shows its own icon; only the chosen row has the tick.
    const row = (name: string) => screen.findByRole("menuitemradio", { name });
    const rows = [
      ["System", "sun-moon"],
      ["Light", "sun"],
      ["Dark", "moon"],
    ] as const;
    for (const [name, icon] of rows) {
      const element = await row(name);
      expect(hasIcon(element, icon), `${name} icon`).toBe(true);
      expect(element.querySelector("svg.lucide-check") !== null, `${name} tick`).toBe(
        name === "Dark",
      );
    }
  });

  it("lists System, Light and Dark in that order, each with its name", async () => {
    const app = await freshApp();
    screen = app.screen;
    app.render(app.tree());
    const user = app.userEvent.setup();

    await user.click(button());
    const names = (await screen.findAllByRole("menuitemradio")).map((item) =>
      item.textContent?.trim(),
    );
    expect(names).toEqual(["System", "Light", "Dark"]);
  });

  it("the choice still applies when the storage refuses the write, and the page keeps it", async () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("storage blocked");
    });
    const app = await freshApp();
    screen = app.screen;
    app.render(app.tree());
    const user = app.userEvent.setup();

    await user.click(button());
    await user.click(await screen.findByRole("menuitemradio", { name: "Light" }));

    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(button().getAttribute("aria-label")).toBe("Theme: Light");
  });

  it("sends nothing to the API when the choice changes", async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    const app = await freshApp();
    screen = app.screen;
    app.render(app.tree());
    const user = app.userEvent.setup();

    await user.click(button());
    await user.click(await screen.findByRole("menuitemradio", { name: "Dark" }));

    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("with a stored wrong value, shows System and raises no error", async () => {
    localStorage.setItem("theme", "blue");
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const app = await freshApp();
    screen = app.screen;
    app.render(app.tree());

    expect(button().getAttribute("aria-label")).toBe("Theme: System");
    expect(error).not.toHaveBeenCalled();
  });

  it("with the storage throwing on read, shows System and does not crash", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("storage blocked");
    });
    const app = await freshApp();
    screen = app.screen;
    expect(() => app.render(app.tree())).not.toThrow();
    expect(button().getAttribute("aria-label")).toBe("Theme: System");
  });

  it("the server HTML says System, and after hydration with a stored Dark the button shows Dark, with no hydration error", async () => {
    localStorage.setItem("theme", "dark");
    const app = await freshApp();
    screen = app.screen;
    const { hydrateRoot } = await import("react-dom/client");

    // What the server sends: it does not know the stored choice.
    const serverHtml = app.server.renderToString(app.tree());
    expect(serverHtml).toContain('aria-label="Theme: System"');

    const container = document.createElement("div");
    container.innerHTML = serverHtml;
    document.body.appendChild(container);
    const onRecoverableError = vi.fn();
    const error = vi.spyOn(console, "error").mockImplementation(() => {});

    await app.react.act(async () => {
      hydrateRoot(container, app.tree(), { onRecoverableError });
    });

    expect(onRecoverableError).not.toHaveBeenCalled();
    expect(error).not.toHaveBeenCalled();
    expect(button().getAttribute("aria-label")).toBe("Theme: Dark");
    container.remove();
  });
});
