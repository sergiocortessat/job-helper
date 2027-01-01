// @vitest-environment jsdom
import { act, fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { createRef, type ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { VersionCheck } from "@/components/shared/version-check";
import { QueryProvider } from "@/providers/query-provider";
import en from "../../locales/en.json" with { type: "json" };
import { cleanup, stubBrowser } from "./helpers/render";

/** The messages and the query client of the app, kept when the test rerenders. */
function Providers({ children }: { children: ReactNode }) {
  return (
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <QueryProvider>{children}</QueryProvider>
    </NextIntlClientProvider>
  );
}

type State = "idle" | "checking" | "failed" | "retrying";

const CHECKING = en.VersionCheck.checking;
const FAILED = en.VersionCheck.failed;
const UPDATED = en.VersionCheck.updated;

beforeEach(() => {
  stubBrowser(true);
  vi.useFakeTimers();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

/** Renders the check above a heading, as the forms do. */
function renderCheck(
  props: Partial<{
    state: State;
    updated: boolean;
    noticeHeading: string;
    onRetry: () => void;
  }> = {},
) {
  const titleRef = createRef<HTMLHeadingElement>();
  const onRetry = props.onRetry ?? vi.fn();
  const ui = (state: State, updated = false) => (
    <>
      <h1 ref={titleRef} tabIndex={-1}>
        Title
      </h1>
      <VersionCheck
        state={state}
        onRetry={onRetry}
        updated={updated}
        noticeHeading={props.noticeHeading}
        titleRef={titleRef}
      />
    </>
  );
  const result = render(ui(props.state ?? "idle", props.updated), { wrapper: Providers });
  return {
    titleRef,
    onRetry,
    setState: (state: State, updated = false) => result.rerender(ui(state, updated)),
  };
}

const checkingText = () => screen.queryByText(CHECKING);
const advance = (ms: number) => act(() => vi.advanceTimersByTime(ms));

describe("the quiet checking line", () => {
  it("does not show for an answer that comes before 500 ms", () => {
    const view = renderCheck({ state: "checking" });
    advance(499);
    expect(checkingText()).toBeNull();

    view.setState("idle");
    advance(1000);
    expect(checkingText()).toBeNull();
  });

  it("shows from 500 ms and goes away the moment the check ends", () => {
    const view = renderCheck({ state: "checking" });
    advance(499);
    expect(checkingText()).toBeNull();
    advance(1);
    expect(checkingText()).not.toBeNull();

    view.setState("idle");
    expect(checkingText()).toBeNull();
  });

  it("counts each check from zero", () => {
    const view = renderCheck({ state: "checking" });
    advance(500);
    expect(checkingText()).not.toBeNull();
    view.setState("idle");

    // The second check starts at 0, so 400 ms into it there is no line yet.
    view.setState("checking");
    expect(checkingText()).toBeNull();
    advance(400);
    expect(checkingText()).toBeNull();
    advance(100);
    expect(checkingText()).not.toBeNull();
  });

  it("is not delayed by the failure notice", () => {
    renderCheck({ state: "failed" });
    expect(screen.getByText(FAILED)).toBeTruthy();
    expect(checkingText()).toBeNull();
  });
});

describe("a check that failed", () => {
  it("says so with a Try again button, at once", () => {
    renderCheck({ state: "failed" });
    expect(screen.getByText(FAILED)).toBeTruthy();
    expect(screen.getByRole("button", { name: en.VersionCheck.tryAgain })).toBeTruthy();
  });

  it("calls the retry when Try again is pressed, and disables it while it runs", () => {
    const onRetry = vi.fn();
    const view = renderCheck({ state: "failed", onRetry });
    fireEvent.click(screen.getByRole("button", { name: en.VersionCheck.tryAgain }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    view.setState("retrying");
    const button = screen.getByRole("button", { name: en.VersionCheck.tryAgain });
    // focusableWhenDisabled keeps the button focusable, so it is marked with aria-disabled.
    expect(button.getAttribute("aria-disabled")).toBe("true");
  });

  it("keeps the focus on Try again while it runs, and moves it to the title when it goes away", () => {
    const view = renderCheck({ state: "failed" });
    const button = screen.getByRole("button", { name: en.VersionCheck.tryAgain });
    button.focus();

    view.setState("retrying");
    expect(document.activeElement).toBe(
      screen.getByRole("button", { name: en.VersionCheck.tryAgain }),
    );

    view.setState("idle");
    expect(screen.queryByRole("button", { name: en.VersionCheck.tryAgain })).toBeNull();
    expect(document.activeElement).toBe(view.titleRef.current);
  });

  it("keeps the focus where it is when Try again was not focused", () => {
    const view = renderCheck({ state: "failed" });
    const other = document.createElement("input");
    document.body.appendChild(other);
    other.focus();

    view.setState("idle");
    expect(document.activeElement).toBe(other);
    other.remove();
  });
});

describe("a newer version taken by the form", () => {
  it("is announced to screen readers only, with no visible notice", () => {
    renderCheck({ state: "idle", updated: true });
    const announcement = screen.getByText(UPDATED);
    expect(announcement.classList.contains("sr-only")).toBe(true);
    expect(screen.queryByRole("button", { name: en.VersionCheck.tryAgain })).toBeNull();
  });

  it("uses the heading of a notice that the check put on the page", () => {
    renderCheck({ state: "idle", noticeHeading: "The CV changed" });
    expect(screen.getByText("The CV changed")).toBeTruthy();
    expect(screen.queryByText(UPDATED)).toBeNull();
  });
});
