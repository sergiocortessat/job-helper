import { describe, expect, it } from "vitest";
import type { Row } from "../../../features/jobs/types/offers";
import { holdsOffer, noticesOf } from "../../../features/jobs/utils/rows";

function ad(id: string, notices: string[] = []) {
  return { id, notices, title: "Engineer" } as unknown as Row;
}

function groupOf(ads: Row[], notices: string[]): Row {
  return {
    ...ads[0],
    group: { ads, notices, title: "Engineer", place: "Ireland", place_has_city: false },
  } as unknown as Row;
}

describe("which row holds an offer", () => {
  it("holds its own offer, and the ads of its group", () => {
    const row = groupOf([ad("a"), ad("b")], []);

    expect(holdsOffer(row, "a")).toBe(true);
    expect(holdsOffer(row, "b")).toBe(true);
    expect(holdsOffer(row, "z")).toBe(false);
  });

  it("holds only its own offer when it is not a group", () => {
    expect(holdsOffer(ad("a"), "a")).toBe(true);
    expect(holdsOffer(ad("a"), "b")).toBe(false);
  });
});

describe("the notices of an offer in the list", () => {
  it("are the notices of a row that is one offer", () => {
    const row = ad("a", ["location_unknown"]);

    expect(noticesOf(row, "a")).toEqual(["location_unknown"]);
  });

  it("are the notices of the ad, and the notices only the group has", () => {
    const first = ad("a", ["location_unknown"]);
    const second = ad("b", ["location_check_hiring"]);
    const row = groupOf([first, second], ["location_unknown", "location_text_restricts"]);

    expect(noticesOf(row, "b")).toEqual(["location_check_hiring", "location_text_restricts"]);
  });

  it("are none for an ad that the group does not hold", () => {
    expect(noticesOf(groupOf([ad("a")], []), "z")).toEqual([]);
  });
});
