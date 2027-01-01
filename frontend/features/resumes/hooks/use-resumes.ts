"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api/client";
import { listResumesResumesGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";
import type { ResumeSummaryResponse } from "@/lib/api/generated/types.gen";
import { type LoadState, loadState } from "@/lib/load-state";

/** What the CVs page shows. */
export type ResumesView =
  LoadState | { kind: "empty" } | { kind: "ready"; resumes: ResumeSummaryResponse[] };

export function useResumes() {
  const query = useQuery(listResumesResumesGetOptions({ client: apiClient }));

  const resumes = query.data ?? [];
  const view: ResumesView =
    loadState(query) ?? (resumes.length === 0 ? { kind: "empty" } : { kind: "ready", resumes });

  return { view, retry: () => query.refetch() };
}
