"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api/client";
import { loadOfferOffersOfferIdGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";

/** The offer on screen with its text and links, as the profile sees it. */
export function useOffer(offerId: string | null, profileId: string | null) {
  return useQuery({
    ...loadOfferOffersOfferIdGetOptions({
      client: apiClient,
      path: { offer_id: offerId ?? "" },
      query: { profile_id: profileId },
    }),
    enabled: offerId !== null && profileId !== null,
  });
}

export function isUnknownOffer(error: unknown): boolean {
  const body = (error as Partial<ErrorResponse> | null)?.error;
  if (body?.code === "OFFER_NOT_FOUND") return true;
  // The address does not even hold an id.
  return Boolean(body?.details?.some((detail) => detail.field === "path.offer_id"));
}
