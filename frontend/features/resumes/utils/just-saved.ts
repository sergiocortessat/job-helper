import type { ResumeResponse } from "@/lib/api/generated/types.gen";
import { createHandOver } from "@/lib/hand-over";

/** Hands a CV that was just created to its own page. */
export const justSavedResume = createHandOver<ResumeResponse>();
