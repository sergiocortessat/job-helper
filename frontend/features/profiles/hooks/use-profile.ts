"use client";

import { useSavedItem } from "@/hooks/use-saved-item";
import { apiClient } from "@/lib/api/client";
import { loadSearchProfileSearchProfilesProfileIdGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";
import { justSavedProfile } from "../utils/just-saved";

/** One saved profile. */
export function useProfile(id: string) {
  return useSavedItem({
    id,
    query: loadSearchProfileSearchProfilesProfileIdGetOptions({
      client: apiClient,
      path: { profile_id: id },
    }),
    handOver: justSavedProfile,
    notFoundCode: "SEARCH_PROFILE_NOT_FOUND",
    idPath: "path.profile_id",
  });
}
