"use client";

import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { PageFrame } from "@/components/layout/page-frame";
import { Button, buttonVariants } from "@/components/ui/button";
import { Link } from "@/lib/i18n/navigation";
import { LoadError } from "../components/load-error";
import { ResumeForm } from "../components/resume-form";
import { useResume } from "../hooks/use-resume";
import { useRetryFocus } from "../hooks/use-retry-focus";
import { toFormValues } from "../utils/to-form-values";

/** The page of a saved CV. */
export function ResumeSection({ id }: { id: string }) {
  const t = useTranslations("ResumePage");
  const { view, retry, replace, justSaved } = useResume(id);
  const { titleRef, tryAgain } = useRetryFocus(view.kind, retry);

  let title = t("pendingTitle");
  if (view.kind === "ready") {
    title = view.resume.name;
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
          values={toFormValues(view.resume.content, view.resume.name)}
          saved={view.resume}
          justSaved={justSaved}
          titleRef={titleRef}
          onStored={replace}
        />
      ) : (
        <div className="rounded-surface bg-card px-4 py-2 text-card-foreground lg:px-6">
          {/* Always on the page, so screen readers announce each change of its text. */}
          <div role="status">
            {(view.kind === "loading" || view.kind === "retrying") && (
              <p className="py-4 text-muted-foreground">{t("loading")}</p>
            )}
            {view.kind === "error" && <LoadError error={view.error} />}
            {view.kind === "notFound" && <p className="py-4">{t("notFoundText")}</p>}
          </div>
          {view.kind === "notFound" && (
            <Link
              href="/cvs"
              className={buttonVariants({ variant: "secondary", className: "mb-4" })}
            >
              {t("goToCvs")}
            </Link>
          )}
          {/* Stays on the page while it tries again, so the keyboard focus is not lost. */}
          {(view.kind === "error" || view.kind === "retrying") && (
            <Button
              className="mb-4"
              disabled={view.kind === "retrying"}
              focusableWhenDisabled
              onClick={tryAgain}
            >
              {t("tryAgain")}
            </Button>
          )}
        </div>
      )}
    </PageFrame>
  );
}
