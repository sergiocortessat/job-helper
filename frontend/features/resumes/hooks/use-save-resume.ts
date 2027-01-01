"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";
import type { Path, UseFormReturn } from "react-hook-form";
import { apiClient } from "@/lib/api/client";
import {
  listResumesResumesGetQueryKey,
  loadResumeResumesResumeIdGetOptions,
  reviseResumeResumesResumeIdRevisePostMutation,
  saveResumeResumesPostMutation,
} from "@/lib/api/generated/@tanstack/react-query.gen";
import type { ErrorResponse, ResumeResponse } from "@/lib/api/generated/types.gen";
import { CONTACT_NAMES, type ContactName } from "../constants/contact-names";
import type { ResumeFormValues } from "../types/resume-form";
import { formSchema } from "../utils/form-schema";
import { type FieldProblem, type SaveProblem, saveProblem } from "../utils/save-problem";
import { toRequest } from "../utils/to-request";
import { type PartName, partOf } from "./form-context";

type Options = {
  form: UseFormReturn<ResumeFormValues>;
  /** The CV as it was last read or saved. A new CV has none. */
  saved?: ResumeResponse;
  onSaved: (resume: ResumeResponse) => void;
  /** Receives the parts that have an error, to open them. */
  onRejected: (parts: PartName[]) => void;
  onLoaded: (resume: ResumeResponse) => void;
};

export function useSaveResume({ form, saved, onSaved, onRejected, onLoaded }: Options) {
  const t = useTranslations("ResumeForm.contact.names");
  const queryClient = useQueryClient();
  const [problem, setProblem] = useState<SaveProblem | null>(null);
  const [loading, setLoading] = useState(false);
  // True once a save finds that the saved CV is not the one in the form, until it is loaded.
  const [outdated, setOutdated] = useState(false);
  // Stops a second press that arrives before the button is drawn as disabled.
  const running = useRef(false);

  // Also when the person has left the form by the time the answer arrives.
  const refreshList = () =>
    queryClient.invalidateQueries({
      queryKey: listResumesResumesGetQueryKey({ client: apiClient }),
    });
  const create = useMutation({
    ...saveResumeResumesPostMutation({ client: apiClient }),
    onSuccess: refreshList,
  });
  const revise = useMutation({
    ...reviseResumeResumesResumeIdRevisePostMutation({ client: apiClient }),
    onSuccess: refreshList,
  });

  function reject(found: SaveProblem, fields: FieldProblem[]) {
    for (const { path, message } of fields) {
      form.setError(path as Path<ResumeFormValues>, { message });
    }
    onRejected(fields.map(({ path }) => partOf(path)));
    if (found.kind === "changed") setOutdated(true);
    setProblem(found);
  }

  function save() {
    if (running.current) return;
    form.clearErrors();
    setProblem(null);

    // A copy of what is sent, to choose the error texts by it.
    const values = structuredClone(form.getValues());
    const labels = Object.fromEntries(CONTACT_NAMES.map((name) => [name, t(name)])) as Record<
      ContactName,
      string
    >;
    const checked = formSchema(labels).safeParse(values);
    if (!checked.success) {
      const fields = checked.error.issues.map((issue) => ({
        path: issue.path.join("."),
        message: issue.message,
      }));
      reject({ kind: "fields", other: false }, fields);
      return;
    }

    const { content, formPaths } = toRequest(values);
    running.current = true;
    // These callbacks do not run if the person has left the page by then.
    const callbacks = {
      onSuccess: onSaved,
      onError: (error: unknown) => {
        const rejected = saveProblem(error, values, formPaths);
        reject(rejected.problem, rejected.fields);
      },
      onSettled: () => {
        running.current = false;
      },
    };
    if (saved) {
      revise.mutate(
        {
          path: { resume_id: saved.id },
          body: { version: saved.version, name: values.name, content },
        },
        callbacks,
      );
    } else {
      create.mutate({ body: { name: values.name, content } }, callbacks);
    }
  }

  /** Replaces what is in the form with the saved CV. If it cannot be read, nothing changes. */
  async function loadSaved() {
    if (!saved || running.current) return;
    running.current = true;
    setLoading(true);
    try {
      const resume = await queryClient.fetchQuery({
        ...loadResumeResumesResumeIdGetOptions({
          client: apiClient,
          path: { resume_id: saved.id },
        }),
        staleTime: 0,
        gcTime: 0,
      });
      setProblem(null);
      setOutdated(false);
      onLoaded(resume);
    } catch (error) {
      const gone = (error as Partial<ErrorResponse>)?.error?.code === "RESUME_NOT_FOUND";
      setProblem(gone ? { kind: "gone" } : { kind: "changed", loadFailed: true });
    } finally {
      running.current = false;
      setLoading(false);
    }
  }

  return {
    save,
    loadSaved,
    problem,
    outdated,
    clearProblem: () => setProblem(null),
    /** A save has been sent and has no answer yet. */
    sending: create.isPending || revise.isPending,
    /** Nothing in the form can be changed. */
    saving: create.isPending || revise.isPending || loading,
  };
}
