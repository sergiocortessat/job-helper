"use client";

import { useTranslations } from "next-intl";
import { useEffect, useRef } from "react";
import { PageFrame } from "@/components/layout/page-frame";
import { Button } from "@/components/ui/button";
import { ResumeList } from "../components/resume-list";
import { ResumesStatus } from "../components/resumes-status";
import { useResumes } from "../hooks/use-resumes";

export function ResumesSection() {
  const t = useTranslations("CvsPage");
  const { view, retry } = useResumes();
  const titleRef = useRef<HTMLHeadingElement>(null);
  const retriedByButton = useRef(false);

  // The button goes away when its retry works, so the focus moves to the title.
  useEffect(() => {
    if (retriedByButton.current && (view.kind === "ready" || view.kind === "empty")) {
      titleRef.current?.focus();
    }
    if (view.kind !== "retrying") {
      retriedByButton.current = false;
    }
  }, [view.kind]);

  function tryAgain() {
    retriedByButton.current = true;
    retry();
  }

  let title = t("pendingTitle");
  if (view.kind === "ready") {
    title = t("title", { count: view.resumes.length });
  } else if (view.kind === "empty") {
    title = t("title", { count: 0 });
  }

  return (
    <PageFrame title={title} titleRef={titleRef}>
      <div className="rounded-surface bg-card px-4 py-2 text-card-foreground lg:px-6">
        {/* Always on the page, so screen readers announce each change of its text. */}
        <div role="status">
          <ResumesStatus view={view} />
        </div>
        {view.kind === "ready" && <ResumeList resumes={view.resumes} />}
        {/* Stays on the page while it tries again, so the keyboard focus is not lost. */}
        {(view.kind === "error" || view.kind === "retrying") && (
          <Button
            className="mb-4 data-disabled:opacity-50"
            disabled={view.kind === "retrying"}
            focusableWhenDisabled
            onClick={tryAgain}
          >
            {t("tryAgain")}
          </Button>
        )}
      </div>
    </PageFrame>
  );
}
