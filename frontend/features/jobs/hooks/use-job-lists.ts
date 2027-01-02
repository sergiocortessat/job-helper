"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api/client";
import {
  listProfileOffersSearchProfilesProfileIdOffersGetOptions,
  listSearchProfilesSearchProfilesGetOptions,
} from "@/lib/api/generated/@tanstack/react-query.gen";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";
import { type LoadState, loadState } from "@/lib/load-state";

export type JobsState = LoadState | { kind: "notFound" | "noProfile" | "ready" };

function isUnknownProfile(error: unknown): boolean {
  const body = (error as Partial<ErrorResponse> | null)?.error;
  if (body?.code === "SEARCH_PROFILE_NOT_FOUND") return true;
  // The address does not even hold an id.
  return Boolean(body?.details?.some((detail) => detail.field === "path.profile_id"));
}

/**
 * The profiles, and the offers of one of them: the one of the address, or the first one. With
 * one in the address, both are asked at once.
 */
export function useJobLists(chosen: string | null) {
  const profiles = useQuery(listSearchProfilesSearchProfilesGetOptions({ client: apiClient }));
  const profileId = chosen ?? profiles.data?.[0]?.id ?? null;
  const offers = useQuery({
    ...listProfileOffersSearchProfilesProfileIdOffersGetOptions({
      client: apiClient,
      path: { profile_id: profileId ?? "" },
    }),
    enabled: profileId !== null,
  });

  let state: JobsState = { kind: "ready" };
  if (!profileId) {
    state = profiles.data ? { kind: "noProfile" } : (loadState(profiles) ?? { kind: "loading" });
  } else if (isUnknownProfile(offers.error)) {
    state = { kind: "notFound" };
  } else if (!offers.data) {
    state = loadState(offers) ?? { kind: "loading" };
  }

  return {
    profileId,
    state,
    profiles,
    offers,
    retry: () => {
      if (!profiles.data) profiles.refetch();
      if (profileId) offers.refetch();
    },
  };
}
