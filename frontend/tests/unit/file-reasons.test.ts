import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { importFailureReason } from "@/features/resumes/utils/import-failure";
import { apiError } from "./helpers/resume-fixtures";

const backendFile = join(
  import.meta.dirname,
  "../../../backend/src/job_helper/application/resumes/preview_resume_import.py",
);

const fileError = (message: string) => ({
  error: { code: "INVALID_RESUME_FILE", message, details: [{ field: "body.file", message }] },
});

describe("reasons of a file the API cannot read", () => {
  it("the backend still sends these four reasons", () => {
    const source = readFileSync(backendFile, "utf8");

    for (const message of [
      "it is larger than 1 MB",
      "it is not a UTF-8 text file",
      "two items have the same id",
      "no sections, projects or jobs were found",
    ]) {
      expect(source).toContain(message);
    }
  });

  it.each([
    ["it is larger than 1 MB", "tooLarge"],
    ["it is not a UTF-8 text file", "notUtf8"],
    ["two items have the same id", "sameId"],
    ["no sections, projects or jobs were found", "noContent"],
  ])("explains %s as %s", (message, reason) => {
    expect(importFailureReason(fileError(message))).toBe(reason);
  });

  it("says the API does not answer when no answer arrives", () => {
    expect(importFailureReason(new TypeError("Failed to fetch"))).toBe("apiDown");
    expect(importFailureReason(new DOMException("timed out", "TimeoutError"))).toBe("apiDown");
  });

  it("says other for a message it does not know", () => {
    expect(importFailureReason(fileError("some other text"))).toBe("other");
  });

  it("says other for an error of another code, even with a known message", () => {
    const error = apiError("INVALID_REQUEST", [
      { field: "body.file", message: "it is larger than 1 MB" },
    ]);

    expect(importFailureReason(error)).toBe("other");
  });

  it("says other when the error has no details", () => {
    expect(importFailureReason(apiError("INVALID_RESUME_FILE"))).toBe("other");
  });
});
