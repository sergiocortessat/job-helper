// Fictional CV data for the tests of the resume screens. No real person is named here.
import type { ResumeContentBody, ResumeResponse } from "@/lib/api/generated/types.gen";

export const SAMPLE_CONTENT: ResumeContentBody = {
  full_name: "Ana Example",
  contact: { email: "ana@example.test", phone: "+00 000 000 000" },
  sections: [
    { id: "s-1", title: "Profile", text: "Engineer who writes tests.", is_skill: false },
    { id: "k-1", title: "Languages", text: "Spanish, English", is_skill: true },
  ],
  projects: [
    {
      id: "p-1",
      title: "Sample project",
      note: "Fictional",
      bullets: [{ id: "pb-1", text: "Built a parser" }],
    },
  ],
  roles: [
    {
      id: "r-1",
      title: "Developer",
      company: "Example Corp",
      period: "2020-2024",
      location: "Remote",
      bullets: [{ id: "rb-1", text: "Shipped features" }],
    },
  ],
};

export const SAMPLE_RESUME: ResumeResponse = {
  id: "resume-1",
  name: "Sample CV",
  version: 1,
  created_at: "2026-12-29T10:00:00Z",
  updated_at: "2026-12-30T12:00:00Z",
  content: SAMPLE_CONTENT,
};

/** A copy, so a test can change it without changing the others. */
export function copyOf<T>(value: T): T {
  return structuredClone(value);
}

/** An error body of the API, as the client throws it. */
export function apiError(code: string, details?: { field: string | null; message: string }[]) {
  return { error: { code, message: code, details: details ?? [] } };
}
