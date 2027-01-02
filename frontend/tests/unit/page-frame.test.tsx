// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactElement, ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PageFrame } from "@/components/layout/page-frame";
import ErrorPage from "../../app/[locale]/error";
import NotFoundPage from "../../app/[locale]/not-found";
import en from "../../locales/en.json" with { type: "json" };

vi.mock("@/lib/i18n/navigation", async () => {
  const React = await import("react");
  return {
    Link: ({ href, children, ...props }: { href: string; children: ReactNode }) =>
      React.createElement("a", { href, ...props }, children),
    usePathname: () => "/cvs",
  };
});

afterEach(cleanup);

function withMessages(ui: ReactElement) {
  return render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      {ui}
    </NextIntlClientProvider>,
  );
}

describe("page frame", () => {
  it("has the product name, the menu and one h1 with the title", () => {
    withMessages(<PageFrame title="Test title">content</PageFrame>);

    expect(screen.getByText("job-helper")).toBeTruthy();
    expect(screen.getByRole("navigation", { name: "Main menu" })).toBeTruthy();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Test title");
  });

  it("marks the current page in the menu and shows Jobs, Profiles and CVs", () => {
    withMessages(<PageFrame title="t">content</PageFrame>);

    const links = screen.getAllByRole("link");
    expect(links).toHaveLength(3);
    expect(links[0].getAttribute("href")).toBe("/jobs");
    expect(links[0].getAttribute("aria-current")).toBe(null);
    expect(links[1].getAttribute("href")).toBe("/profiles");
    expect(links[1].getAttribute("aria-current")).toBe(null);
    expect(links[2].getAttribute("href")).toBe("/cvs");
    expect(links[2].getAttribute("aria-current")).toBe("page");
  });
});

describe("error page", () => {
  it("has the title in the h1 and a Try again button that calls retry", () => {
    const retry = vi.fn();
    withMessages(<ErrorPage retry={retry} />);

    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Something went wrong");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it("keeps the header and the menu", () => {
    withMessages(<ErrorPage retry={() => {}} />);

    expect(screen.getByRole("navigation", { name: "Main menu" })).toBeTruthy();
    expect(screen.getByRole("button", { name: /^Theme:/ })).toBeTruthy();
  });
});

describe("page not found", () => {
  it("has the header, the h1 and a link to the home page", () => {
    withMessages(<NotFoundPage />);

    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Page not found");
    expect(screen.getByRole("navigation", { name: "Main menu" })).toBeTruthy();
    expect(screen.getByRole("button", { name: /^Theme:/ })).toBeTruthy();
    const home = screen.getByRole("link", { name: "Go to the home page" });
    expect(home.getAttribute("href")).toBe("/");
  });
});
