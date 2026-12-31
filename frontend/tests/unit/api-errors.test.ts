import { describe, expect, it } from "vitest";
import { apiErrorKind } from "@/lib/api/errors";

describe("apiErrorKind", () => {
  it("reads a request with no answer as the API not answering", () => {
    expect(apiErrorKind(new TypeError("Failed to fetch"))).toBe("apiDown");
  });

  it("reads the time limit as the API not answering", () => {
    const timeout = new DOMException("The operation timed out.", "TimeoutError");
    expect(apiErrorKind(timeout)).toBe("apiDown");
  });

  it("reads DATABASE_UNAVAILABLE as the database not answering", () => {
    expect(apiErrorKind({ error: { code: "DATABASE_UNAVAILABLE" } })).toBe("databaseDown");
  });

  it("reads any other body as an unknown error", () => {
    expect(apiErrorKind({ error: { code: "SOMETHING_ELSE", detail: "raw" } })).toBe("unknownError");
    expect(apiErrorKind("plain text body")).toBe("unknownError");
    expect(apiErrorKind(null)).toBe("unknownError");
  });
});
