"use client";

import { useSavedItem } from "@/hooks/use-saved-item";
import { apiClient } from "@/lib/api/client";
import { loadResumeResumesResumeIdGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";
import { justSavedResume } from "../utils/just-saved";

/** One saved CV. */
export function useResume(id: string) {
  return useSavedItem({
    id,
    query: loadResumeResumesResumeIdGetOptions({ client: apiClient, path: { resume_id: id } }),
    handOver: justSavedResume,
    notFoundCode: "RESUME_NOT_FOUND",
    idPath: "path.resume_id",
  });
}
