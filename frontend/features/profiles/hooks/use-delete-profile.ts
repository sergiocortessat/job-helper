"use client";

import { useDeleteSaved } from "@/hooks/use-delete-saved";
import { apiClient } from "@/lib/api/client";
import { listSearchProfilesSearchProfilesGetQueryKey } from "@/lib/api/generated/@tanstack/react-query.gen";
import { deleteSearchProfileSearchProfilesProfileIdDelete } from "@/lib/api/generated/sdk.gen";
import { deletedProfile } from "../utils/just-saved";
import { deleteProblem } from "../utils/save-problem";
import { profileQuery } from "./use-profile";

/** Deletes a saved profile. A new one has no id. */
export function useDeleteProfile(id = "") {
  return useDeleteSaved({
    id,
    queryKey: profileQuery(id).queryKey,
    listKey: listSearchProfilesSearchProfilesGetQueryKey({ client: apiClient }),
    notFoundCode: "SEARCH_PROFILE_NOT_FOUND",
    request: (version) =>
      deleteSearchProfileSearchProfilesProfileIdDelete({
        client: apiClient,
        path: { profile_id: id },
        query: { version },
        throwOnError: true,
      }),
    readProblem: deleteProblem,
    destination: "/profiles",
    handOver: deletedProfile,
  });
}
