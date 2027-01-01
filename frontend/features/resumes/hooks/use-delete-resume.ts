"use client";

import { type QueryClient, useQueryClient } from "@tanstack/react-query";
import { useDeleteSaved } from "@/hooks/use-delete-saved";
import { apiClient } from "@/lib/api/client";
import {
  listResumesResumesGetQueryKey,
  listSearchProfilesSearchProfilesGetOptions,
} from "@/lib/api/generated/@tanstack/react-query.gen";
import { deleteResumeResumesResumeIdDelete } from "@/lib/api/generated/sdk.gen";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";
import type { DeleteProblem } from "@/lib/save-problem";
import { deletedResume } from "../utils/just-saved";
import { deleteProblem } from "../utils/save-problem";
import { resumeQuery } from "./use-resume";

type InUse = Extract<DeleteProblem, { kind: "inUse" }>;

/** The refusal of a CV that profiles use, with their names. */
class CvInUse extends Error {
  constructor(readonly profiles: InUse["profiles"]) {
    super("RESUME_IN_USE");
  }
}

/** The profiles that use a CV, as the API says now, or `null` if it does not answer. */
async function profilesUsing(client: QueryClient, resumeId: string): Promise<InUse["profiles"]> {
  const query = listSearchProfilesSearchProfilesGetOptions({ client: apiClient });
  // A request that is already running may bring an older list.
  await client.cancelQueries({ queryKey: query.queryKey });
  try {
    const profiles = await client.fetchQuery({ ...query, staleTime: 0 });
    return profiles
      .filter((profile) => profile.resume_id === resumeId)
      .map(({ id, name }) => ({ id, name }));
  } catch {
    // The notice says that the names could not be loaded.
    return null;
  }
}

/** Deletes a saved CV. A new one has no id. */
export function useDeleteResume(id = "") {
  const client = useQueryClient();

  /** The deletion runs until the names are known too. */
  async function request(version: number) {
    try {
      await deleteResumeResumesResumeIdDelete({
        client: apiClient,
        path: { resume_id: id },
        query: { version },
        throwOnError: true,
      });
    } catch (error) {
      if ((error as Partial<ErrorResponse>)?.error?.code !== "RESUME_IN_USE") throw error;
      throw new CvInUse(await profilesUsing(client, id));
    }
  }

  return useDeleteSaved({
    id,
    queryKey: resumeQuery(id).queryKey,
    listKey: listResumesResumesGetQueryKey({ client: apiClient }),
    notFoundCode: "RESUME_NOT_FOUND",
    request,
    readProblem: (error) =>
      error instanceof CvInUse ? { kind: "inUse", profiles: error.profiles } : deleteProblem(error),
    destination: "/cvs",
    handOver: deletedResume,
  });
}
