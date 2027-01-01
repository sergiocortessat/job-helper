"use client";

import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { PageFrame } from "@/components/layout/page-frame";
import { DeletedMessage } from "@/components/shared/deleted-message";
import { useRetryFocus } from "@/hooks/use-retry-focus";
import { ListNotice } from "../components/list-notice";
import { ProfileForm } from "../components/profile-form";
import { ProfileStates } from "../components/profile-states";
import { ProfileTabs } from "../components/profile-tabs";
import { COUNTRIES } from "../constants/codes";
import { useNames } from "../hooks/use-names";
import { useProfile } from "../hooks/use-profile";
import { useProfiles } from "../hooks/use-profiles";
import { useResumes } from "../hooks/use-resumes";
import { deletedProfile, retriedProfile } from "../utils/just-saved";
import { titleSentence } from "../utils/title-sentence";
import { toFormValues } from "../utils/to-form-values";
import { waitFor } from "../utils/wait-for";

/** The page of a saved profile. */
export function ProfileSection({ id }: { id: string }) {
  const t = useTranslations("ProfilesPage");
  const sentence = useTranslations("ProfileTitle");
  const locale = useLocale();
  const { nameOf } = useNames("region", COUNTRIES);
  const profiles = useProfiles();
  const resumes = useResumes();
  const { view, check, retry, replace, justSaved } = useProfile(id);

  // The form needs the profile and the CVs. A profile that does not exist needs nothing else.
  const state = view.kind === "notFound" ? view : waitFor(view, resumes.view);
  const ready = !state && view.kind === "ready" ? view.item : undefined;

  function retryFailed() {
    if (view.kind !== "ready") retry();
    if (resumes.view.kind !== "ready") resumes.retry();
  }
  const { titleRef, tryAgain } = useRetryFocus(state?.kind ?? "ready", retryFailed);

  // The focus starts on the title of a profile that was just created, or that "Try again" opened.
  const [retried] = useState(() => Boolean(retriedProfile.peek(id)));
  const titleFocus = justSaved || (retried && Boolean(ready));
  useEffect(() => {
    if (!titleFocus) return;
    titleRef.current?.focus();
    retriedProfile.forget();
  }, [titleFocus, titleRef]);

  let title = t("pendingProfileTitle");
  if (ready) title = titleSentence(ready, sentence, nameOf, locale);
  else if (view.kind === "notFound") title = t("notFoundTitle");

  return (
    <PageFrame
      title={title}
      titleRef={titleRef}
      tabs={
        <ProfileTabs
          profiles={profiles.view.kind === "ready" ? profiles.view.items : []}
          currentId={id}
        />
      }
    >
      <DeletedMessage handOver={deletedProfile} at="/profiles" titleRef={titleRef} />
      <ListNotice kind={profiles.view.kind} onRetry={profiles.retry} />
      {state && (
        <ProfileStates state={state} loadingText={t("loadingProfile")} onRetry={tryAgain} />
      )}
      {ready && resumes.view.kind === "ready" && (
        <ProfileForm
          values={toFormValues(ready)}
          saved={ready}
          resumes={resumes.view.items}
          justSaved={justSaved}
          check={check}
          titleRef={titleRef}
          onStored={replace}
        />
      )}
    </PageFrame>
  );
}
