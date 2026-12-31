export type ApiErrorKind = "apiDown" | "databaseDown" | "unknownError";

/**
 * What went wrong in a call to the API.
 *
 * The client throws the body of an error response. When no response arrives, `fetch` throws a
 * TypeError, or a TimeoutError after the time limit.
 */
export function apiErrorKind(error: unknown): ApiErrorKind {
  if (error instanceof TypeError || (error as Error | null)?.name === "TimeoutError") {
    return "apiDown";
  }
  const code = (error as { error?: { code?: unknown } } | null)?.error?.code;
  return code === "DATABASE_UNAVAILABLE" ? "databaseDown" : "unknownError";
}
