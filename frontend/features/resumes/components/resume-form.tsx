"use client";

import { useTranslations } from "next-intl";
import { type RefObject, useCallback, useEffect, useRef, useState } from "react";
import { FormProvider, useForm } from "react-hook-form";
import { useLeaveGuard } from "@/hooks/use-leave-guard";
import type { ResumeResponse } from "@/lib/api/generated/types.gen";
import { FormContext, type PartName } from "../hooks/form-context";
import { useSaveResume } from "../hooks/use-save-resume";
import type { ResumeFormValues } from "../types/resume-form";
import { toFormValues } from "../utils/to-form-values";
import { DiscardDialog } from "./discard-dialog";
import { ContactPart } from "./resume-form/contact-part";
import { JobsPart } from "./resume-form/jobs-part";
import { NamePart } from "./resume-form/name-part";
import { ProjectsPart } from "./resume-form/projects-part";
import { SectionsPart } from "./resume-form/sections-part";
import { SaveBar } from "./save-bar";
import { SaveNotice } from "./save-notice";

type Props = {
  /** Fill the form when it first appears. */
  values: ResumeFormValues;
  /** The saved CV. A new one has none. */
  saved?: ResumeResponse;
  /** A CV read from a file is not saved, even before anything changes. */
  fromFile?: boolean;
  /** True when this page was opened by saving a new CV. */
  justSaved?: boolean;
  /** The page title, which takes the focus after saving or discarding. */
  titleRef: RefObject<HTMLHeadingElement | null>;
  /** The CV was saved, or its saved version was loaded. */
  onStored: (resume: ResumeResponse) => void;
  onDiscardNew?: () => void;
};

/** The form of a CV, new or saved. */
export function ResumeForm(props: Props) {
  const { values, saved, fromFile, justSaved, titleRef, onStored, onDiscardNew } = props;
  const t = useTranslations("ResumeForm");
  const dialogText = useTranslations("DiscardDialog");
  // Errors come from a save and stay until the next one.
  const form = useForm<ResumeFormValues>({
    defaultValues: values,
    reValidateMode: "onSubmit",
  });
  const { isDirty } = form.formState;

  const [openParts, setOpenParts] = useState<ReadonlySet<PartName>>(new Set<PartName>());
  const setPartOpen = useCallback((part: PartName, open: boolean) => {
    setOpenParts((parts) => {
      const next = new Set(parts);
      if (open) next.add(part);
      else next.delete(part);
      return next;
    });
  }, []);

  // Shown until the next change. Set after the first draw, so screen readers announce it.
  const [showSaved, setShowSaved] = useState(false);
  useEffect(() => {
    if (justSaved) setShowSaved(true);
  }, [justSaved]);
  useEffect(() => {
    if (isDirty) setShowSaved(false);
  }, [isDirty]);

  /** Fills the form again with a CV the API sent. */
  function show(resume: ResumeResponse) {
    form.reset(toFormValues(resume.content, resume.name));
    onStored(resume);
    titleRef.current?.focus();
  }

  // A new CV that was just saved stays on screen until its own page opens.
  const [created, setCreated] = useState(false);
  const leaving = useLeaveGuard(!created && (isDirty || Boolean(fromFile)));

  const { save, loadSaved, problem, outdated, clearProblem, sending, saving } = useSaveResume({
    form,
    saved,
    onSaved: (resume) => {
      // The person chose to leave while saving: do not bring them back.
      if (leaving.hasLeft()) return;
      if (saved) {
        show(resume);
        setShowSaved(true);
      } else {
        setCreated(true);
        onStored(resume);
      }
    },
    onLoaded: show,
    onRejected: (parts) => {
      for (const part of parts) setPartOpen(part, true);
    },
  });

  const [asking, setAsking] = useState(false);
  const discarded = useRef(false);
  const discardRef = useRef<HTMLButtonElement>(null);

  function askToDiscard() {
    discarded.current = false;
    setAsking(true);
  }

  function discard() {
    discarded.current = true;
    setAsking(false);
    if (!saved) {
      onDiscardNew?.();
    } else if (outdated) {
      // What the form started from is old: go back to what is saved now.
      loadSaved();
    } else {
      form.reset(toFormValues(saved.content, saved.name));
      clearProblem();
    }
  }

  const barShown = !saved || isDirty;

  return (
    <FormProvider {...form}>
      <FormContext value={{ saving, openParts, setPartOpen }}>
        <SaveNotice problem={problem} isNew={!saved} onLoadSaved={loadSaved} />
        {/* Always on the page, so screen readers announce its text when it arrives. */}
        <div role="status">
          {showSaved && !isDirty && <p className="mb-4 font-medium">{t("saved")}</p>}
        </div>
        {/* The browser is asked to remember nothing of the CV. */}
        <form
          autoComplete="off"
          noValidate
          onSubmit={(event) => event.preventDefault()}
          // For a long text, the browser only brings the cursor into view, and the bar could
          // hide the rest of the box.
          onKeyUp={(event) => {
            if (event.key === "Tab") (event.target as Element).scrollIntoView({ block: "nearest" });
          }}
          className="divide-y rounded-surface bg-card px-4 text-card-foreground lg:px-6"
        >
          <NamePart />
          <ContactPart />
          <SectionsPart kind="textSections" />
          <SectionsPart kind="skills" />
          <JobsPart />
          <ProjectsPart />
        </form>
        {barShown && (
          <SaveBar
            isNew={!saved}
            saving={saving}
            discardRef={discardRef}
            onDiscard={askToDiscard}
            onSave={() => {
              setShowSaved(false);
              save();
            }}
          />
        )}
        <DiscardDialog
          open={asking && !leaving.asking}
          title={dialogText("discardTitle")}
          onKeep={() => setAsking(false)}
          onDiscard={discard}
          // After discarding, the "Discard" button is gone. While the saved version loads it is
          // still there, and the focus then goes to the title or to the notice.
          finalFocus={() =>
            discarded.current && !outdated ? titleRef.current : discardRef.current
          }
        />
        <DiscardDialog
          open={leaving.asking}
          title={dialogText("leaveTitle")}
          text={sending ? dialogText("savingText") : undefined}
          onKeep={leaving.stay}
          onDiscard={leaving.leave}
          // Back to where it was, unless the page is being left.
          finalFocus={() => !leaving.hasLeft()}
        />
      </FormContext>
    </FormProvider>
  );
}
