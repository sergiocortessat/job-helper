import { describe, expect, it } from "vitest";
import type { Row } from "../../../features/jobs/types/offers";
import { applyMark, chunks, type Mark } from "../../../features/jobs/utils/marks";

const AT = "2027-01-02T09:00:00Z";
const BEFORE = "2026-12-01T10:00:00Z";

function ad(id: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    title: "Engineer",
    company: "Example Labs",
    worldwide: false,
    regions: [],
    countries: ["PL"],
    open_countries: ["PL"],
    workplace: "remote",
    status: "new",
    posted_on: null,
    added_at: BEFORE,
    status_changed_at: BEFORE,
    notices: [],
    closed: false,
    group: null,
    ...overrides,
  } as unknown as Row;
}

/** A group of new ads, shown as one row at its first ad. */
function groupRow(ids: string[]): Row {
  const ads = ids.map((id) => ({ ...ad(id), place: "Warsaw, Poland", links: [] }));
  const group = {
    title: "Engineer",
    place: "Warsaw, Poland",
    place_has_city: true,
    ad_count: ids.length,
    more_ads: ids.length - 1,
    notices: [],
    ads,
  };
  return { ...ad(ids[0]), group } as unknown as Row;
}

function dataOf(offers: Row[]) {
  return {
    counts: { new: 0, saved: 0, applied: 0, interview: 0, offer: 0, rejected: 0, dismissed: 0 },
    offers,
    work_country: "PL",
  } as unknown as Parameters<typeof applyMark>[0];
}

function markOf(ids: string[], status: Mark["status"], extra: Partial<Mark> = {}): Mark {
  return {
    ids,
    status,
    profileId: "profile",
    several: ids.length > 1,
    title: "Engineer",
    at: AT,
    ...extra,
  };
}

describe("a mark on the list", () => {
  it("moves one offer to its new status, with the date of the mark, and counts it there", () => {
    const data = dataOf([ad("a")]);

    const next = applyMark(data, markOf(["a"], "dismissed"));

    expect(next.offers).toHaveLength(1);
    expect(next.offers[0].status).toBe("dismissed");
    expect(next.offers[0].status_changed_at).toBe(AT);
    expect(next.counts.new).toBe(0);
    expect(next.counts.dismissed).toBe(1);
  });

  it("keeps the date of an offer that already has the status", () => {
    const data = dataOf([ad("a")]);

    const next = applyMark(data, markOf(["a"], "new"));

    expect(next.offers[0].status_changed_at).toBe(BEFORE);
  });

  it("leaves the other offers of the list as they are", () => {
    const data = dataOf([ad("a"), ad("b", { status: "saved" })]);

    const next = applyMark(data, markOf(["a"], "dismissed"));

    expect(next.offers[1]).toEqual(data.offers[1]);
    expect(next.counts.saved).toBe(1);
  });

  it("takes a whole group out as one row per ad, and counts each of them", () => {
    const data = dataOf([groupRow(["a", "b", "c"])]);

    const next = applyMark(data, markOf(["a", "b", "c"], "dismissed"));

    expect(next.offers.map((row) => row.id)).toEqual(["a", "b", "c"]);
    expect(next.offers.every((row) => row.group === null)).toBe(true);
    expect(next.counts.new).toBe(0);
    expect(next.counts.dismissed).toBe(3);
  });

  it("takes out one ad of a group of three and keeps the other two grouped", () => {
    const data = dataOf([groupRow(["a", "b", "c"])]);

    const next = applyMark(data, markOf(["b"], "dismissed"));

    expect(next.offers).toHaveLength(2);
    const [kept, dismissed] = next.offers;
    expect(kept.group?.ad_count).toBe(2);
    expect(kept.group?.more_ads).toBe(1);
    expect(kept.group?.ads.map((ad) => ad.id)).toEqual(["a", "c"]);
    expect(dismissed.id).toBe("b");
    expect(dismissed.group).toBeNull();
    expect(dismissed.status).toBe("dismissed");
  });

  it("leaves the last ad of a group as a row of its own, not as a group", () => {
    const data = dataOf([groupRow(["a", "b", "c"])]);

    const next = applyMark(data, markOf(["a", "b"], "dismissed"));

    expect(next.offers.map((row) => row.id)).toEqual(["c", "a", "b"]);
    expect(next.offers[0].group).toBeNull();
    expect(next.counts.new).toBe(1);
    expect(next.counts.dismissed).toBe(2);
  });

  it("keeps the place of the group on the ad that stays first", () => {
    const data = dataOf([groupRow(["a", "b"])]);

    const next = applyMark(data, markOf(["a"], "dismissed"));

    expect(next.offers[0].id).toBe("b");
    expect(next.offers[0].group).toBeNull();
  });

  it("does nothing to a row that has none of the ids", () => {
    const data = dataOf([groupRow(["a", "b"]), ad("z")]);

    const next = applyMark(data, markOf(["q"], "dismissed"));

    expect(next.offers).toEqual(data.offers);
  });
});

describe("an undo on the list", () => {
  it("brings the rows back where they were, and takes out the ones it changed", () => {
    const group = groupRow(["a", "b", "c"]);
    const data = dataOf([group, ad("z")]);
    const dismissed = applyMark(data, markOf(["a", "b", "c"], "dismissed"));
    const undo = markOf([], "new", { restore: [{ row: group, index: 0 }] });

    const restored = applyMark(dismissed, undo);

    expect(restored.offers.map((row) => row.id)).toEqual(["a", "z"]);
    expect(restored.offers[0].group?.ad_count).toBe(3);
    expect(restored.counts.dismissed).toBe(0);
    expect(restored.counts.new).toBe(2);
  });
});

describe("requests in pieces", () => {
  it("cuts a list into pieces of the size, the last one shorter", () => {
    expect(chunks([1, 2, 3, 4, 5], 2)).toEqual([[1, 2], [3, 4], [5]]);
  });

  it("has no piece for an empty list", () => {
    expect(chunks([], 500)).toEqual([]);
  });
});
