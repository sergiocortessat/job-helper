"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { apiClient } from "@/lib/api/client";
import { loadResumeResumesResumeIdGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";
import type { ErrorResponse, ResumeResponse } from "@/lib/api/generated/types.gen";
import { forgetJustSaved, peekJustSaved } from "../utils/just-saved";
import { type LoadState, loadState } from "./load-state";

export type ResumeView =
  LoadState | { kind: "notFound" } | { kind: "ready"; resume: ResumeResponse };

/** One saved CV. The first answer of this visit is kept: later ones never replace the form. */
export function useResume(id: string) {
  const query = useQuery({
    ...loadResumeResumesResumeIdGetOptions({ client: apiClient, path: { resume_id: id } }),
    // A new visit asks again, and nothing refreshes it behind the form.
    gcTime: 0,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  // A CV that was just saved on the import page is shown at once, from that answer.
  const [justSaved] = useState(() => peekJustSaved(id));
  const [current, setCurrent] = useState(justSaved);
  if (query.data && !current) {
    setCurrent(query.data);
  }
  useEffect(forgetJustSaved, []);

  let view: ResumeView;
  if (current) {
    view = { kind: "ready", resume: current };
  } else if (query.isError && isNotFound(query.error)) {
    view = { kind: "notFound" };
  } else {
    view = loadState(query) ?? { kind: "loading" };
  }

  return {
    view,
    retry: () => query.refetch(),
    /** After a save, or after loading the saved version. */
    replace: setCurrent,
    justSaved: Boolean(justSaved),
  };
}

/** No CV has this id, or the address does not even hold an id. */
function isNotFound(error: unknown): boolean {
  const body = (error as Partial<ErrorResponse> | null)?.error;
  if (body?.code === "RESUME_NOT_FOUND") return true;
  return (
    body?.code === "INVALID_REQUEST" &&
    Boolean(body.details?.some((detail) => detail.field === "path.resume_id"))
  );
}
