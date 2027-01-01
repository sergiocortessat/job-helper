"use client";

import { useLocale, useTranslations } from "next-intl";
import { type RefObject, useState } from "react";
import { FormProvider, useForm } from "react-hook-form";
import { DeleteButton } from "@/components/shared/delete-button";
import { SaveBar } from "@/components/shared/save-bar";
import { UnsavedDialogs } from "@/components/shared/unsaved-dialogs";
import { VersionCheck } from "@/components/shared/version-check";
import { SaveFormContext } from "@/hooks/form-context";
import { useDiscardQuestion } from "@/hooks/use-discard-question";
import { useIsDesktop } from "@/hooks/use-is-desktop";
import { useKeptFocus } from "@/hooks/use-kept-focus";
import { useLeaveGuard } from "@/hooks/use-leave-guard";
import { useOpenParts } from "@/hooks/use-open-parts";
import { type ItemCheck, leaveGone } from "@/hooks/use-saved-item";
import { useSavedMessage } from "@/hooks/use-saved-message";
import type { ResumeSummaryResponse, SearchProfileResponse } from "@/lib/api/generated/types.gen";
import { COUNTRIES, LANGUAGES } from "../../constants/codes";
import { useDeleteProfile } from "../../hooks/use-delete-profile";
import { useNames } from "../../hooks/use-names";
import { useSaveProfile } from "../../hooks/use-save-profile";
import type { ProfileFormValues } from "../../types/profile-form";
import { partsOf } from "../../utils/field-paths";
import { toFormValues } from "../../utils/to-form-values";
import { ProfileNotice } from "../profile-notice";
import { BasicsPart } from "./basics-part";
import { SkipPart } from "./skip-part";
import { TitlesPart } from "./titles-part";
import { WantPart } from "./want-part";
import { WherePart } from "./where-part";

type Props = {
  /** Fill the form when it first appears. */
  values: ProfileFormValues;
  /** The saved profile. A new one has none. */
  saved?: SearchProfileResponse;
  resumes: ResumeSummaryResponse[];
  /** What checking for changes says about the saved profile. */
  check?: ItemCheck<SearchProfileResponse>;
  /** True when this page was opened by saving a new profile. */
  justSaved?: boolean;
  /** The page title, which takes the focus after saving or discarding. */
  titleRef: RefObject<HTMLHeadingElement | null>;
  /** The profile was saved, or its saved version was loaded. */
  onStored: (profile: SearchProfileResponse) => void;
  onDiscardNew?: () => void;
};

/** The form of a profile, new or saved. */
export function ProfileForm(props: Props) {
  const { values, saved, resumes, justSaved, check, titleRef, onStored, onDiscardNew } = props;
  const t = useTranslations("ProfileForm");
  const locale = useLocale();
  const languages = useNames("language", LANGUAGES).options;
  const countries = useNames("region", COUNTRIES).options;
  const desktop = useIsDesktop();
  const noticeText = useTranslations("ProfileNotice");
  // Errors come from a save and stay until the next one.
  const form = useForm<ProfileFormValues>({ defaultValues: values, reValidateMode: "onSubmit" });
  const { isDirty } = form.formState;

  const { openParts, setPartOpen } = useOpenParts();
  const keepFocus = useKeptFocus();
  const { showSaved, announceSaved, hideSaved } = useSavedMessage(justSaved, isDirty);

  /** Fills the form with a profile the API sent, and leaves the focus where it is. */
  function fill(profile: SearchProfileResponse) {
    form.reset(toFormValues(profile));
    onStored(profile);
  }

  /** Fills the form again after a save or a load, and moves to the title. */
  function show(profile: SearchProfileResponse) {
    fill(profile);
    titleRef.current?.focus();
  }

  // A new profile that was just saved stays on screen until its own page opens.
  const [created, setCreated] = useState(false);
  const deletion = useDeleteProfile(saved?.id);
  const leaving = useLeaveGuard(!created && !deletion.busy && isDirty);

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
  } = useSaveProfile({
    form,
    saved,
    lists: { languages, countries, locale },
    onSaved: (profile) => {
      // The person chose to leave while saving: do not bring them back.
      if (leaving.hasLeft()) return;
      if (saved) {
        show(profile);
        announceSaved();
      } else {
        setCreated(true);
        onStored(profile);
      }
    },
    onLoaded: show,
    newer: check?.newer,
    gone: check?.gone,
    locked: deletion.busy,
    onNewer: (profile) => keepFocus(() => fill(profile)),
    onGone: check && (() => leaveGone(check, titleRef)),
    onRejected: (paths) => {
      for (const part of paths.flatMap(partsOf)) setPartOpen(part, true);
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
      form.reset(toFormValues(saved));
      clearProblem();
      // With nothing left to keep, a gone profile leaves the page.
      if (check?.gone) leaveGone(check, titleRef);
    }
  }

  const barShown = !saved || isDirty;
  const basics = <BasicsPart resumes={resumes} />;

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
        <ProfileNotice problem={problem} isNew={!saved} onLoadSaved={loadSaved} />
        {/* Always on the page, so screen readers announce its text when it arrives. */}
        <div role="status">{showSaved && <p className="mb-4 font-medium">{t("saved")}</p>}</div>
        {/* The browser is asked to remember nothing of the profile. */}
        <form
          autoComplete="off"
          noValidate
          onSubmit={(event) => event.preventDefault()}
          // For a long text, the browser only brings the cursor into view, and the bar could
          // hide the rest of the box.
          onKeyUp={(event) => {
            if (event.key === "Tab") (event.target as Element).scrollIntoView({ block: "nearest" });
          }}
          className="rounded-surface bg-card px-4 text-card-foreground lg:px-6"
        >
          {desktop ? (
            <div className="grid grid-cols-2 items-start gap-14">
              <div className="min-w-0 divide-y">
                {basics}
                <WherePart />
                <WantPart />
              </div>
              <div className="min-w-0 divide-y">
                <TitlesPart />
                <SkipPart />
              </div>
            </div>
          ) : (
            <div className="divide-y">
              {basics}
              <TitlesPart />
              <WherePart />
              <SkipPart />
              <WantPart />
            </div>
          )}
        </form>
        {saved && (
          <DeleteButton
            texts="ProfileDelete"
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
          text={t("discard.text")}
          savingText={t("discard.savingText")}
          onDiscard={discard}
        />
      </SaveFormContext>
    </FormProvider>
  );
}
