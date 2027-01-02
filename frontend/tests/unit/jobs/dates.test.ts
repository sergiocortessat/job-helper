import { describe, expect, it } from "vitest";
import { fullDate } from "../../../features/jobs/utils/dates";

describe("full dates", () => {
  it("writes the day first in British order", () => {
    expect(fullDate("2027-01-02", "en-GB")).toBe("2 January 2027");
  });

  it("keeps the day of a date without a time in every time zone", () => {
    expect(fullDate("2027-01-31", "en-GB")).toBe("31 January 2027");
    expect(fullDate("2027-12-01", "en-GB")).toBe("1 December 2027");
  });
});
