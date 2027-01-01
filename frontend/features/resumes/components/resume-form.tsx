"use client";

import { useTranslations } from "next-intl";
import { type RefObject, useState } from "react";
import { FormProvider, useForm } from "react-hook-form";
import { DeleteButton } from "@/components/shared/delete-button";
import { SaveBar } from "@/components/shared/save-bar";
import { UnsavedDialogs } from "@/components/shared/unsaved-dialogs";
import { VersionCheck } from "@/components/shared/version-check";
import { SaveFormContext } from "@/hooks/form-context";
import { useDiscardQuestion } from "@/hooks/use-discard-question";
import { useKeptFocus } from "@/hooks/use-kept-focus";
import { useLeaveGuard } from "@/hooks/use-leave-guard";
import { useOpenParts } from "@/hooks/use-open-parts";
import { type ItemCheck, leaveGone } from "@/hooks/use-saved-item";
import { useSavedMessage } from "@/hooks/use-saved-message";
import type { ResumeResponse } from "@/lib/api/generated/types.gen";
import { useDeleteResume } from "../hooks/use-delete-resume";
import { useSaveResume } from "../hooks/use-save-resume";
import type { ResumeFormValues } from "../types/resume-form";
import { toFormValues } from "../utils/to-form-values";
import { ContactPart } from "./resume-form/contact-part";
import { JobsPart } from "./resume-form/jobs-part";
import { NamePart } from "./resume-form/name-part";
import { ProjectsPart } from "./resume-form/projects-part";
import { SectionsPart } from "./resume-form/sections-part";
import { SaveNotice } from "./save-notice";

type Props = {
  /** Fill the form when it first appears. */
  values: ResumeFormValues;
  /** The saved CV. A new one has none. */
  saved?: ResumeResponse;
  /** A CV read from a file is not saved, even before anything changes. */
  fromFile?: boolean;
  /** What checking for changes says about the saved CV. */
  check?: ItemCheck<ResumeResponse>;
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
  const { values, saved, fromFile, justSaved, check, titleRef, onStored, onDiscardNew } = props;
  const t = useTranslations("ResumeForm");
  const dialogText = useTranslations("DiscardDialog");
  const noticeText = useTranslations("SaveNotice");
  // Errors come from a save and stay until the next one.
  const form = useForm<ResumeFormValues>({
    defaultValues: values,
    reValidateMode: "onSubmit",
  });
  const { isDirty } = form.formState;

  const { openParts, setPartOpen } = useOpenParts();
  const keepFocus = useKeptFocus();
  const { showSaved, announceSaved, hideSaved } = useSavedMessage(justSaved, isDirty);

  /** Fills the form with a CV the API sent, and leaves the focus where it is. */
  function fill(resume: ResumeResponse) {
    form.reset(toFormValues(resume.content, resume.name));
    onStored(resume);
  }

  /** Fills the form again after a save or a load, and moves to the title. */
  function show(resume: ResumeResponse) {
    fill(resume);
    titleRef.current?.focus();
  }

  // A new CV that was just saved stays on screen until its own page opens.
  const [created, setCreated] = useState(false);
  const deletion = useDeleteResume(saved?.id);
  const leaving = useLeaveGuard(!created && !deletion.busy && (isDirty || Boolean(fromFile)));

  const {
    save,
    loadSaved,
    refuseDelete,
    problem,
    outdated,
    updated,
    clearProblem,
    sending,
    saving,
  } = useSaveResume({
    form,
    saved,
    onSaved: (resume) => {
      // The person chose to leave while saving: do not bring them back.
      if (leaving.hasLeft()) return;
      if (saved) {
        show(resume);
        announceSaved();
      } else {
        setCreated(true);
        onStored(resume);
      }
    },
    onLoaded: show,
    newer: check?.newer,
    gone: check?.gone,
    locked: deletion.busy,
    onNewer: (resume) => keepFocus(() => fill(resume)),
    onGone: check && (() => leaveGone(check, titleRef)),
    onRejected: (parts) => {
      for (const part of parts) setPartOpen(part, true);
    },
  });

  const question = useDiscardQuestion(titleRef, outdated);

  function discard() {
    question.confirm();
    if (!saved) {
      onDiscardNew?.();
    } else if (outdated) {
      // What the form started from is old: go back to what is saved now.
      loadSaved();
    } else {
      form.reset(toFormValues(saved.content, saved.name));
      clearProblem();
      // With nothing left to keep, a gone CV leaves the page.
      if (check?.gone) leaveGone(check, titleRef);
    }
  }

  const barShown = !saved || isDirty;

  return (
    <FormProvider {...form}>
      <SaveFormContext value={{ saving, openParts, setPartOpen }}>
        {check && (
          <VersionCheck
            state={check.state}
            onRetry={check.retry}
            updated={updated}
            noticeHeading={problem?.quiet ? noticeText(`${problem.kind}.heading`) : undefined}
            titleRef={titleRef}
          />
        )}
        <SaveNotice problem={problem} isNew={!saved} onLoadSaved={loadSaved} />
        {/* Always on the page, so screen readers announce its text when it arrives. */}
        <div role="status">{showSaved && <p className="mb-4 font-medium">{t("saved")}</p>}</div>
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
        {saved && (
          <DeleteButton
            texts="ResumeDelete"
            item={saved}
            unsaved={isDirty}
            disabled={saving}
            onConfirm={(asked) => {
              hideSaved();
              deletion.remove(asked, refuseDelete);
            }}
          />
        )}
        {barShown && (
          <SaveBar
            status={saved ? t("bar.changed") : t("bar.notSaved")}
            discardText={t("bar.discard")}
            saveText={t("bar.save")}
            saving={saving}
            discardRef={question.discardRef}
            onDiscard={question.ask}
            onSave={() => {
              hideSaved();
              save();
            }}
          />
        )}
        <UnsavedDialogs
          question={question}
          leaving={leaving}
          sending={sending}
          text={dialogText("text")}
          savingText={dialogText("savingText")}
          onDiscard={discard}
        />
      </SaveFormContext>
    </FormProvider>
  );
}
