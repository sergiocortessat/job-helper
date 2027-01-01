import { cleanup, render } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { vi } from "vitest";
import { QueryProvider } from "@/providers/query-provider";
import en from "../../../locales/en.json" with { type: "json" };

export { cleanup };

/** The page as the browser draws it: the messages, and the query client of the app. */
export function renderWithProviders(ui: ReactNode) {
  return render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <QueryProvider>{ui}</QueryProvider>
    </NextIntlClientProvider>,
  );
}

/**
 * What the browser has and jsdom lacks: the layout width (desktop from 1024 px, or the phone) and
 * the size observer of the save bar.
 */
export function stubBrowser(desktop: boolean) {
  // jsdom has no layout: a link scrolls its field into view, which the browser does.
  if (!Element.prototype.scrollIntoView) Element.prototype.scrollIntoView = () => {};
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: desktop,
    media: query,
    onchange: null,
    addEventListener: () => {},
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
    dispatchEvent: () => false,
  }));
}
