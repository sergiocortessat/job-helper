"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api/client";
import { type ApiErrorKind, apiErrorKind } from "@/lib/api/errors";
import { listResumesResumesGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";
import type { ResumeSummaryResponse } from "@/lib/api/generated/types.gen";

/** What the CVs page shows. */
export type ResumesView =
  | { kind: "loading" }
  | { kind: "empty" }
  | { kind: "ready"; resumes: ResumeSummaryResponse[] }
  | { kind: "error"; error: ApiErrorKind }
  | { kind: "retrying" };

export function useResumes() {
  const { data, error, errorUpdateCount, isError, isPending, isFetching, refetch } = useQuery(
    listResumesResumesGetOptions({ client: apiClient }),
  );

  let view: ResumesView;
  // With no list yet, a new try goes back to "pending", so the error count tells it apart.
  if (isFetching && errorUpdateCount > 0 && (isPending || isError)) {
    view = { kind: "retrying" };
  } else if (isError) {
    // Also when an older list is still in memory.
    view = { kind: "error", error: apiErrorKind(error) };
  } else if (isPending) {
    view = { kind: "loading" };
  } else if (data.length === 0) {
    view = { kind: "empty" };
  } else {
    view = { kind: "ready", resumes: data };
  }

  return { view, retry: () => refetch() };
}
