"use client";

import { useTranslations } from "next-intl";
import { PageFrame } from "@/components/layout/page-frame";
import { DeletedMessage } from "@/components/shared/deleted-message";
import { Button, buttonVariants } from "@/components/ui/button";
import { useRetryFocus } from "@/hooks/use-retry-focus";
import { Link } from "@/lib/i18n/navigation";
import { ResumeList } from "../components/resume-list";
import { ResumesStatus } from "../components/resumes-status";
import { useResumes } from "../hooks/use-resumes";
import { deletedResume } from "../utils/just-saved";

export function ResumesSection() {
  const t = useTranslations("CvsPage");
  const { view, retry } = useResumes();
  const { titleRef, tryAgain } = useRetryFocus(view.kind, retry);

  let title = t("pendingTitle");
  if (view.kind === "ready") {
    title = t("title", { count: view.resumes.length });
  } else if (view.kind === "empty") {
    title = t("title", { count: 0 });
  }

  return (
    <PageFrame
      title={title}
      titleRef={titleRef}
      action={
        <Link href="/cvs/import" className={buttonVariants({ variant: "header" })}>
          {t("importCv")}
        </Link>
      }
    >
      <DeletedMessage handOver={deletedResume} at="/cvs" titleRef={titleRef} />
      <div className="rounded-surface bg-card px-4 py-2 text-card-foreground lg:px-6">
        {/* Always on the page, so screen readers announce each change of its text. */}
        <div role="status">
          <ResumesStatus view={view} />
        </div>
        {view.kind === "ready" && <ResumeList resumes={view.resumes} />}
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
    </PageFrame>
  );
}
