"use client";

import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { PageFrame } from "@/components/layout/page-frame";
import { ItemStates } from "@/components/shared/item-states";
import { useRetryFocus } from "@/hooks/use-retry-focus";
import { CvsLoadError } from "../components/load-error";
import { ResumeForm } from "../components/resume-form";
import { useResume } from "../hooks/use-resume";
import { toFormValues } from "../utils/to-form-values";

/** The page of a saved CV. */
export function ResumeSection({ id }: { id: string }) {
  const t = useTranslations("ResumePage");
  const { view, check, retry, replace, justSaved } = useResume(id);
  const { titleRef, tryAgain } = useRetryFocus(view.kind, retry);

  let title = t("pendingTitle");
  if (view.kind === "ready") {
    title = view.item.name;
  } else if (view.kind === "notFound") {
    title = t("notFoundTitle");
  }

  // The page of a CV that was just created: the focus starts on its title.
  useEffect(() => {
    if (justSaved) titleRef.current?.focus();
  }, [justSaved, titleRef]);

  return (
    <PageFrame title={title} titleRef={titleRef}>
      {view.kind === "ready" ? (
        <ResumeForm
          values={toFormValues(view.item.content, view.item.name)}
          saved={view.item}
          justSaved={justSaved}
          check={check}
          titleRef={titleRef}
          onStored={replace}
        />
      ) : (
        <ItemStates
          kind={view.kind}
          loadingText={t("loading")}
          error={view.kind === "error" && <CvsLoadError error={view.error} />}
          notFound={{ text: t("notFoundText"), backHref: "/cvs", backText: t("goToCvs") }}
          retryText={t("tryAgain")}
          onRetry={tryAgain}
        />
      )}
    </PageFrame>
  );
}
