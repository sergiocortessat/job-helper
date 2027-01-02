// @vitest-environment jsdom
import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useMarkFocus } from "../../../features/jobs/hooks/use-mark-focus";
import { cleanup } from "../helpers/render";

function page(html: string) {
  document.body.innerHTML = html;
}

afterEach(() => {
  cleanup();
  document.body.innerHTML = "";
});

describe("where the focus goes after a mark", () => {
  it("goes to the undo button of the message", () => {
    page(`<header><h1 tabindex="-1">Jobs</h1></header><button data-undo>Undo</button>`);
    const { result } = renderHook(() => useMarkFocus(false, "new"));

    act(() => result.current({ kind: "undo" }));

    expect(document.activeElement?.textContent).toBe("Undo");
  });

  it("goes to the link of the row it names", () => {
    page(`<ul><li data-row="b"><a href="/jobs?offer=b">Engineer</a></li></ul>`);
    const { result } = renderHook(() => useMarkFocus(false, "new"));

    act(() => result.current({ kind: "row", id: "b" }));

    expect(document.activeElement?.tagName).toBe("A");
    expect(document.activeElement?.closest("[data-row]")?.getAttribute("data-row")).toBe("b");
  });

  it("goes to the title of the open offer, even on the phone", () => {
    page(`<article><h2 data-offer-title tabindex="-1">Engineer</h2></article>`);
    const { result } = renderHook(() => useMarkFocus(true, "new"));

    act(() => result.current({ kind: "title" }));

    expect(document.activeElement?.hasAttribute("data-offer-title")).toBe(true);
  });

  it("waits on the phone while an offer is open, for a target that is not the title", () => {
    page(`<ul><li data-row="b"><a href="#">Engineer</a></li></ul>`);
    const { result } = renderHook(() => useMarkFocus(true, "new"));

    act(() => result.current({ kind: "row", id: "b" }));

    expect(document.activeElement?.tagName).not.toBe("A");
  });

  it("forgets a target that never came when the view changes", () => {
    page(`<ul><li data-row="b"><a href="#">Engineer</a></li></ul>`);
    const { result, rerender } = renderHook(({ view }) => useMarkFocus(false, view), {
      initialProps: { view: "new" },
    });

    act(() => result.current({ kind: "row", id: "missing" }));
    rerender({ view: "saved" });
    page(`<ul><li data-row="missing"><a href="#">Engineer</a></li></ul>`);
    rerender({ view: "saved" });

    expect(document.activeElement?.tagName).not.toBe("A");
  });
});
