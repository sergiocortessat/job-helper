"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api/client";
import { listResumesResumesGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";
import { listView } from "../utils/list-view";

/** The saved CVs, which a profile chooses from. */
export function useResumes() {
  return listView(useQuery(listResumesResumesGetOptions({ client: apiClient })));
}
