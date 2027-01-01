// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useLeaveGuard } from "@/hooks/use-leave-guard";

vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

afterEach(cleanup);

/** A page with a link of each kind, and the guard on or off. */
function Page({ unsaved }: { unsaved: boolean }) {
  const guard = useLeaveGuard(unsaved);
  return (
    <>
      {guard.asking && <p>asking</p>}
      <a href="/cvs">other page</a>
      <a href="/cvs/resume-1">other CV</a>
      <a href="/?sort=new">this page with a query</a>
      <a href="#field-name">a field of this page</a>
      <a href="/">this page</a>
      <a href="https://example.test/">another site</a>
      <a href="/cvs" target="_blank" rel="noopener">
        a new tab
      </a>
    </>
  );
}

/** True when the click went through, that is, nothing cancelled it. */
function clickOf(name: string, init: MouseEventInit = {}) {
  return fireEvent.click(screen.getByRole("link", { name }), init);
}

describe("leaving the page with a link of the web app", () => {
  it.each([
    ["a link to another page", "other page", {}],
    ["a link to another CV", "other CV", {}],
  ])("asks for %s, and cancels the click", (_case, name, init) => {
    render(<Page unsaved />);

    const went = clickOf(name, init);

    expect(went).toBe(false);
    expect(screen.getByText("asking")).toBeTruthy();
  });

  it.each([
    ["a click with Ctrl", "other page", { ctrlKey: true }],
    ["a click with Shift", "other page", { shiftKey: true }],
    ["a middle click", "other page", { button: 1 }],
    ["a link to a new tab", "a new tab", {}],
    ["a link to another site", "another site", {}],
    ["a link to a field of this page", "a field of this page", {}],
    ["a link to the same page", "this page", {}],
    ["a link to the same page with a query", "this page with a query", {}],
  ])("does not ask for %s", (_case, name, init) => {
    render(<Page unsaved />);

    clickOf(name, init);

    expect(screen.queryByText("asking")).toBeNull();
  });

  it("does not ask when nothing is unsaved", () => {
    render(<Page unsaved={false} />);

    const went = clickOf("other page");

    expect(went).toBe(true);
    expect(screen.queryByText("asking")).toBeNull();
  });
});

describe("the browser's question", () => {
  it("asks before the page is left only with changes", () => {
    const { unmount } = render(<Page unsaved={false} />);
    const clean = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(clean);
    expect(clean.defaultPrevented).toBe(false);
    unmount();

    render(<Page unsaved />);
    const dirty = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(dirty);
    expect(dirty.defaultPrevented).toBe(true);
  });

  it("asks for a CV read from a file, which is unsaved from the start", () => {
    render(<Page unsaved />);

    clickOf("other page");

    expect(screen.getByText("asking")).toBeTruthy();
  });
});
