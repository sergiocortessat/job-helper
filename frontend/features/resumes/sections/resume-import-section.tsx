"use client";

import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import { PageFrame } from "@/components/layout/page-frame";
import { Button } from "@/components/ui/button";
import { FileButton } from "@/components/ui/file-button";
import type { ResumeResponse } from "@/lib/api/generated/types.gen";
import { useRouter } from "@/lib/i18n/navigation";
import { ResumeForm } from "../components/resume-form";
import { useResumeImport } from "../hooks/use-resume-import";
import type { ResumeFormValues } from "../types/resume-form";
import { justSavedResume } from "../utils/just-saved";
import { emptyFormValues, toFormValues } from "../utils/to-form-values";

type NewResume = { from: "file" | "empty"; values: ResumeFormValues };

/** First the choice of a file, then the form of the new CV. Both live only in this page. */
export function ResumeImportSection() {
  const t = useTranslations("ImportPage");
  const [newResume, setNewResume] = useState<NewResume | null>(null);
  const { readFile, reading, failure } = useResumeImport((content) =>
    setNewResume({ from: "file", values: toFormValues(content) }),
  );
  const titleRef = useRef<HTMLHeadingElement>(null);
  const router = useRouter();

  // The button that was pressed is gone with the step it was in: the file choice or the form.
  const changedStep = useRef(false);
  useEffect(() => {
    if (changedStep.current) titleRef.current?.focus();
    changedStep.current = newResume !== null;
  }, [newResume]);

  function openSavedPage(resume: ResumeResponse) {
    justSavedResume.keep(resume);
    router.replace(`/cvs/${resume.id}`);
  }

  let title = t("title");
  if (newResume) {
    title = newResume.from === "file" ? t("reviewTitle") : t("newTitle");
  }

  return (
    <PageFrame title={title} titleRef={titleRef}>
      {newResume ? (
        <ResumeForm
          values={newResume.values}
          fromFile={newResume.from === "file"}
          titleRef={titleRef}
          onStored={openSavedPage}
          onDiscardNew={() => setNewResume(null)}
        />
      ) : (
        <div className="flex flex-col items-start gap-4 rounded-surface bg-card px-4 py-6 text-card-foreground lg:px-6">
          <div>
            <h2 className="font-semibold text-form-heading">{t("heading")}</h2>
            <p className="text-muted-foreground text-sm">{t("text")}</p>
          </div>
          {/* Always on the page, so screen readers announce each change of its text. */}
          <div role="status" className="wrap-anywhere empty:hidden">
            {reading && <p>{t("reading")}</p>}
            {failure && (
              <>
                <p className="font-medium text-destructive">{t(`failures.${failure.reason}`)}</p>
                <p className="text-muted-foreground text-sm">
                  {t(failure.reason === "apiDown" ? "chooseAgain" : "chooseAnother", {
                    file: failure.fileName,
                  })}
                </p>
              </>
            )}
          </div>
          <FileButton accept=".md" onFile={readFile} disabled={reading} focusableWhenDisabled>
            {t("chooseFile")}
          </FileButton>
          <div className="flex flex-col items-start gap-3 self-stretch border-t pt-4">
            <p className="text-muted-foreground text-sm">{t("noFile")}</p>
            <Button
              variant="secondary"
              disabled={reading}
              focusableWhenDisabled
              onClick={() => setNewResume({ from: "empty", values: emptyFormValues() })}
            >
              {t("startEmpty")}
            </Button>
          </div>
        </div>
      )}
    </PageFrame>
  );
}
