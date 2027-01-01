"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import type { UseFormReturn } from "react-hook-form";
import { useSaveForm } from "@/hooks/use-save-form";
import { apiClient } from "@/lib/api/client";
import {
  listResumesResumesGetQueryKey,
  loadResumeResumesResumeIdGetOptions,
  reviseResumeResumesResumeIdRevisePostMutation,
  saveResumeResumesPostMutation,
} from "@/lib/api/generated/@tanstack/react-query.gen";
import type { ResumeResponse } from "@/lib/api/generated/types.gen";
import { CONTACT_NAMES, type ContactName } from "../constants/contact-names";
import type { ResumeFormValues } from "../types/resume-form";
import { partOf } from "../utils/field-paths";
import { formSchema } from "../utils/form-schema";
import { saveProblem } from "../utils/save-problem";
import { toRequest } from "../utils/to-request";

type Options = {
  form: UseFormReturn<ResumeFormValues>;
  /** The CV as it was last read or saved. A new CV has none. */
  saved?: ResumeResponse;
  onSaved: (resume: ResumeResponse) => void;
  /** Receives the parts that have an error, to open them. */
  onRejected: (parts: string[]) => void;
  onLoaded: (resume: ResumeResponse) => void;
};

export function useSaveResume({ form, saved, onSaved, onRejected, onLoaded }: Options) {
  const t = useTranslations("ResumeForm.contact.names");
  const queryClient = useQueryClient();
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

  function check(values: ResumeFormValues) {
    const labels = Object.fromEntries(CONTACT_NAMES.map((name) => [name, t(name)])) as Record<
      ContactName,
      string
    >;
    const checked = formSchema(labels).safeParse(values);
    return (checked.error?.issues ?? []).map((issue) => ({
      path: issue.path.join("."),
      message: issue.message,
    }));
  }

  function loadResume(id: string) {
    return queryClient.fetchQuery({
      ...loadResumeResumesResumeIdGetOptions({ client: apiClient, path: { resume_id: id } }),
      staleTime: 0,
      gcTime: 0,
    });
  }

  return useSaveForm<ResumeFormValues, ResumeResponse>({
    form,
    check,
    send: (values, { onSuccess, onRefused, onSettled }) => {
      const { content, formPaths } = toRequest(values);
      // These callbacks do not run if the person has left the page by then.
      const callbacks = {
        onSuccess,
        onError: (error: unknown) => onRefused(saveProblem(error, values, formPaths)),
        onSettled,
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
    },
    sending: create.isPending || revise.isPending,
    load: saved && (() => loadResume(saved.id)),
    notFoundCode: "RESUME_NOT_FOUND",
    onSaved,
    onRejected: (paths) => onRejected(paths.map(partOf)),
    onLoaded,
  });
}
