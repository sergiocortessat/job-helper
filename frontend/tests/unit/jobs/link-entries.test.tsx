// @vitest-environment jsdom
import { fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { type Entry, LinkEntries } from "../../../features/jobs/components/link-entries";
import { cleanup, renderWithProviders, stubBrowser } from "../helpers/render";

// Like Next.js: a click hands the link an object that can cancel the navigation.
vi.mock("@/lib/i18n/navigation", async () => {
  const React = await import("react");
  return {
    Link: ({
      href,
      children,
      onNavigate,
      prefetch: _prefetch,
      scroll: _scroll,
      ...props
    }: {
      href: string;
      children: React.ReactNode;
      onNavigate?: (navigation: { preventDefault: () => void }) => void;
      prefetch?: boolean;
      scroll?: boolean;
    }) =>
      React.createElement(
        "a",
        {
          href,
          ...props,
          onClick: (event: React.MouseEvent) =>
            onNavigate?.({ preventDefault: () => event.preventDefault() }),
        },
        children,
      ),
    usePathname: () => "/jobs",
  };
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const entry = (
  key: string,
  name: string | null,
  pageUrl = `https://jobs.example.test/${key}`,
): Entry => ({
  key,
  name,
  links: [{ source: "jobicy", page_url: pageUrl }],
});

const cities = [
  entry("a", "Warsaw, Poland"),
  entry("b", "Krakow, Poland"),
  entry("c", "Gdansk, Poland"),
];

function renderEntries(props: Partial<Parameters<typeof LinkEntries>[0]> & { desktop: boolean }) {
  stubBrowser(props.desktop);
  return renderWithProviders(
    <LinkEntries
      heading="In 3 cities"
      level="h2"
      entries={cities}
      currentKey={props.currentKey ?? "b"}
      desktopLimit={props.desktopLimit}
    />,
  );
}

describe("the entries on the phone, below 1024 px", () => {
  it("shows only the entry on the page, and says how many more there are", () => {
    renderEntries({ desktop: false, currentKey: "b" });

    expect(screen.queryByText("Warsaw, Poland")).toBeNull();
    expect(screen.getByText("Krakow, Poland")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Show 2 more" })).toBeTruthy();
  });

  it("shows all of them after Show more, and the focus goes to the first new one", () => {
    renderEntries({ desktop: false, currentKey: "b" });

    fireEvent.click(screen.getByRole("button", { name: "Show 2 more" }));

    expect(screen.getByText("Warsaw, Poland")).toBeTruthy();
    expect(screen.getByText("Gdansk, Poland")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Show/ })).toBeNull();
    const focused = document.activeElement;
    expect(focused?.tagName).toBe("A");
    expect(focused?.closest("[data-entry]")?.getAttribute("data-entry")).toBe("a");
  });

  it("marks the entry on the page with the text that says so", () => {
    renderEntries({ desktop: false, currentKey: "b" });

    expect(screen.getByText(/the text on this page/)).toBeTruthy();
  });
});

describe("the entries on the desktop, from 1024 px", () => {
  it("shows the first ones up to the limit when the entry on the page is among them", () => {
    renderEntries({ desktop: true, currentKey: "a", desktopLimit: 2 });

    expect(screen.getByText("Warsaw, Poland")).toBeTruthy();
    expect(screen.getByText("Krakow, Poland")).toBeTruthy();
    expect(screen.queryByText("Gdansk, Poland")).toBeNull();
    expect(screen.getByRole("button", { name: "Show 1 more" })).toBeTruthy();
  });

  it("shows all of them when the entry on the page is past the limit", () => {
    renderEntries({ desktop: true, currentKey: "c", desktopLimit: 2 });

    expect(screen.getByText("Gdansk, Poland")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Show/ })).toBeNull();
  });

  it("shows every entry when there is no limit", () => {
    renderEntries({ desktop: true, currentKey: "a" });

    expect(screen.getAllByRole("listitem")).toHaveLength(3);
  });
});

describe("the links of an entry", () => {
  it("names the source of each link with its translated name, and opens the web address in a new tab", () => {
    renderEntries({ desktop: true, currentKey: "a" });

    const link = screen.getAllByRole("link", { name: "Jobicy" })[0];
    expect(link.getAttribute("href")).toBe("https://jobs.example.test/a");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toContain("noopener");
  });

  it("writes the name of a source that is not a web address as text, never as a link", () => {
    const withScript = [
      {
        key: "a",
        name: "Warsaw, Poland",
        links: [{ source: "jobicy", page_url: "javascript:alert(1)" }],
      },
    ];
    stubBrowser(true);
    renderWithProviders(
      <LinkEntries heading="Links" level="h3" entries={withScript} currentKey="a" />,
    );

    expect(screen.queryByRole("link", { name: "Jobicy" })).toBeNull();
    expect(screen.getByText("Jobicy")).toBeTruthy();
  });

  it("writes an entry without places as a row with its links and no name", () => {
    stubBrowser(true);
    renderWithProviders(
      <LinkEntries heading="Links" level="h3" entries={[entry("a", null)]} currentKey="a" />,
    );

    expect(screen.getByText("Jobicy", { selector: "a" })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 3, name: "Links" })).toBeTruthy();
  });

  it("turns the name of another entry into a link that picks its ad", () => {
    const onPick = vi.fn();
    stubBrowser(true);
    renderWithProviders(
      <LinkEntries
        heading="In 2 cities"
        level="h2"
        entries={[
          { ...entry("a", "Warsaw, Poland"), pick: { href: "/jobs?offer=a", onPick } },
          entry("b", "Krakow, Poland"),
        ]}
        currentKey="b"
      />,
    );

    fireEvent.click(screen.getByRole("link", { name: "Warsaw, Poland" }));

    expect(onPick).toHaveBeenCalledTimes(1);
  });
});
