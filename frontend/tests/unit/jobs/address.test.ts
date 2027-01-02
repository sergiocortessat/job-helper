import { describe, expect, it } from "vitest";
import { parseView, viewHref } from "../../../features/jobs/utils/address";

describe("the address of Jobs", () => {
  it("opens New when there is no tab, and keeps only codes and ids", () => {
    expect(parseView(new URLSearchParams(""))).toEqual({
      profile: null,
      tab: "new",
      status: null,
      country: null,
      offer: null,
    });
  });

  it("ignores an unknown tab, status and country", () => {
    const view = parseView(new URLSearchParams("tab=nope&status=weird&country=ZZ"));

    expect(view.tab).toBe("new");
    expect(view.status).toBeNull();
    expect(view.country).toBeNull();
  });

  it("reads a status only in the All tab", () => {
    expect(parseView(new URLSearchParams("tab=saved&status=applied")).status).toBeNull();
    expect(parseView(new URLSearchParams("tab=all&status=applied")).status).toBe("applied");
  });

  it("writes the same address it was read from, and leaves out the defaults", () => {
    const view = parseView(new URLSearchParams("profile=p1&tab=new&offer=o1"));

    expect(viewHref(view)).toBe("/jobs?profile=p1&offer=o1");
    expect(viewHref(parseView(new URLSearchParams("")))).toBe("/jobs");
  });
});
