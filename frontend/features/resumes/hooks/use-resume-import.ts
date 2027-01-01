"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { apiClient } from "@/lib/api/client";
import { previewResumeImportResumesImportPreviewPostMutation } from "@/lib/api/generated/@tanstack/react-query.gen";
import type { ResumeContentBody } from "@/lib/api/generated/types.gen";
import { type ImportFailureReason, importFailureReason } from "../utils/import-failure";

export type ImportFailure = { reason: ImportFailureReason; fileName: string };

/** Asks the API to read a CV file. Nothing is saved. */
export function useResumeImport(onRead: (content: ResumeContentBody) => void) {
  const preview = useMutation(
    previewResumeImportResumesImportPreviewPostMutation({ client: apiClient }),
  );
  const [failure, setFailure] = useState<ImportFailure | null>(null);

  function readFile(file: File) {
    setFailure(null);
    if (!file.name.toLowerCase().endsWith(".md")) {
      setFailure({ reason: "notMarkdown", fileName: file.name });
      return;
    }
    // These callbacks do not run if the person has left the page by then.
    preview.mutate(
      { body: { file } },
      {
        onSuccess: onRead,
        onError: (error) => setFailure({ reason: importFailureReason(error), fileName: file.name }),
      },
    );
  }

  return { readFile, reading: preview.isPending, failure };
}
