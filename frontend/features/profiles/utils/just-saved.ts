import type { SearchProfileResponse } from "@/lib/api/generated/types.gen";
import { createHandOver } from "@/lib/hand-over";

/** Hands a profile that was just created to its own page. */
export const justSavedProfile = createHandOver<SearchProfileResponse>();

/** The profile that opens after "Try again" on the list of profiles: the focus goes to its title. */
export const retriedProfile = createHandOver<{ id: string }>();

/** The name of a deleted profile, for the page that opens next. Its `id` is the address of that page. */
export const deletedProfile = createHandOver<{ id: string; name: string }>();
