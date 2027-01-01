"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api/client";
import { listSearchProfilesSearchProfilesGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";
import { listView } from "../utils/list-view";

/** The saved profiles, in the order of the API. */
export function useProfiles() {
  return listView(useQuery(listSearchProfilesSearchProfilesGetOptions({ client: apiClient })));
}
