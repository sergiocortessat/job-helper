import { type ApiErrorKind, apiErrorKind } from "@/lib/api/errors";

export type LoadState =
  { kind: "loading" } | { kind: "retrying" } | { kind: "error"; error: ApiErrorKind };

type Query = {
  error: unknown;
  errorUpdateCount: number;
  isError: boolean;
  isPending: boolean;
  isFetching: boolean;
};

/** What to show while a query has no data to draw, or `null` when it has. */
export function loadState(query: Query): LoadState | null {
  const { error, errorUpdateCount, isError, isPending, isFetching } = query;
  // With no data yet, a new try goes back to "pending", so the error count tells it apart.
  if (isFetching && errorUpdateCount > 0 && (isPending || isError)) {
    return { kind: "retrying" };
  }
  // Also when older data is still in memory.
  if (isError) return { kind: "error", error: apiErrorKind(error) };
  if (isPending) return { kind: "loading" };
  return null;
}
