import type { ResumeResponse } from "@/lib/api/generated/types.gen";
import { createHandOver } from "@/lib/hand-over";

/** Hands a CV that was just created to its own page. */
export const justSavedResume = createHandOver<ResumeResponse>();

/** The name of a deleted CV, for the page that opens next. Its `id` is the address of that page. */
export const deletedResume = createHandOver<{ id: string; name: string }>();
