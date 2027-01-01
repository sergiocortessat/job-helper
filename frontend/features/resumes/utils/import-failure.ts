import { apiErrorKind } from "@/lib/api/errors";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";

export type ImportFailureReason =
  "notMarkdown" | "tooLarge" | "notUtf8" | "sameId" | "noContent" | "apiDown" | "other";

// The API tells these apart only by its English text.
const FILE_REASONS: Record<string, ImportFailureReason> = {
  "it is larger than 1 MB": "tooLarge",
  "it is not a UTF-8 text file": "notUtf8",
  "two items have the same id": "sameId",
  "no sections, projects or jobs were found": "noContent",
};

/** Why the API did not read a file. */
export function importFailureReason(error: unknown): ImportFailureReason {
  if (apiErrorKind(error) === "apiDown") return "apiDown";

  const body = (error as Partial<ErrorResponse> | null)?.error;
  const message = body?.details?.[0]?.message;
  if (body?.code === "INVALID_RESUME_FILE" && message && Object.hasOwn(FILE_REASONS, message)) {
    return FILE_REASONS[message];
  }
  return "other";
}
