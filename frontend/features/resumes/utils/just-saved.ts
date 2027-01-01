import type { ResumeResponse } from "@/lib/api/generated/types.gen";

// A new CV gets its own page when it is saved. This hands the answer to that page, in memory
// only: nothing of it goes to the address or to the storage of the browser.
let justSaved: ResumeResponse | undefined;

export function keepJustSaved(resume: ResumeResponse) {
  justSaved = resume;
}

export function peekJustSaved(id: string): ResumeResponse | undefined {
  return justSaved?.id === id ? justSaved : undefined;
}

export function forgetJustSaved() {
  justSaved = undefined;
}
