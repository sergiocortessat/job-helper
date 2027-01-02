import { describe, expect, it } from "vitest";
import { daysAgo } from "../../../features/jobs/utils/age";

// The browser's own time zone: the dates are local, with no UTC offset written in the test.
const at = (year: number, month: number, day: number, hour = 0, minute = 0) =>
  new Date(year, month - 1, day, hour, minute);

describe("the age of an offer in days", () => {
  it("is zero on the same calendar day, late or early", () => {
    expect(daysAgo("2027-01-02", at(2027, 1, 2, 23, 59))).toBe(0);
    expect(daysAgo("2027-01-02", at(2027, 1, 2, 0, 0))).toBe(0);
  });

  it("changes at midnight of the browser, not at midnight in UTC", () => {
    expect(daysAgo("2027-01-01", at(2027, 1, 2, 0, 1))).toBe(1);
    expect(daysAgo("2027-01-01", at(2027, 1, 1, 23, 59))).toBe(0);
  });

  it("uses the calendar day of a timestamp in local time", () => {
    const published = new Date(2027, 0, 1, 23, 30).toISOString();
    expect(daysAgo(published, at(2027, 1, 2, 8, 0))).toBe(1);
  });

  it("counts whole days across a month", () => {
    expect(daysAgo("2026-12-20", at(2027, 1, 2, 12))).toBe(13);
  });

  it("never goes below zero for a date in the future", () => {
    expect(daysAgo("2027-01-05", at(2027, 1, 2))).toBe(0);
  });
});
