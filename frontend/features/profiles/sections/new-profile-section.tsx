"use client";

import { useTranslations } from "next-intl";
import { PageFrame } from "@/components/layout/page-frame";
import { useRetryFocus } from "@/hooks/use-retry-focus";
import type { SearchProfileResponse } from "@/lib/api/generated/types.gen";
import { useRouter } from "@/lib/i18n/navigation";
import { FirstSteps } from "../components/first-steps";
import { ListNotice } from "../components/list-notice";
import { ProfileForm } from "../components/profile-form";
import { ProfileStates } from "../components/profile-states";
import { ProfileTabs } from "../components/profile-tabs";
import { useProfiles } from "../hooks/use-profiles";
import { useResumes } from "../hooks/use-resumes";
import { justSavedProfile } from "../utils/just-saved";
import { toFormValues } from "../utils/to-form-values";
import { waitFor } from "../utils/wait-for";

/** The page of a profile that is not saved yet. It needs a CV. */
export function NewProfileSection() {
  const t = useTranslations("ProfilesPage");
  const profiles = useProfiles();
  const resumes = useResumes();
  const router = useRouter();
  const waiting = waitFor(resumes.view);
  const noCv = resumes.view.kind === "ready" && resumes.view.items.length === 0;
  const { titleRef, tryAgain } = useRetryFocus(waiting?.kind ?? "ready", resumes.retry);

  function openSavedPage(profile: SearchProfileResponse) {
    justSavedProfile.keep(profile);
    router.replace(`/profiles/${profile.id}`);
  }

  let title = t("newTitle");
  if (waiting) title = t("pendingProfileTitle");
  else if (noCv) title = t("emptyTitle");

  return (
    <PageFrame
      title={title}
      titleRef={titleRef}
      tabs={
        !noCv && (
          <ProfileTabs profiles={profiles.view.kind === "ready" ? profiles.view.items : []} isNew />
        )
      }
    >
      {!noCv && <ListNotice kind={profiles.view.kind} onRetry={profiles.retry} />}
      {waiting && (
        <ProfileStates state={waiting} loadingText={t("loadingProfile")} onRetry={tryAgain} />
      )}
      {noCv && <FirstSteps hasCv={false} />}
      {!waiting && !noCv && resumes.view.kind === "ready" && (
        <ProfileForm
          values={toFormValues()}
          resumes={resumes.view.items}
          titleRef={titleRef}
          onStored={openSavedPage}
          onDiscardNew={() => router.push("/profiles")}
        />
      )}
    </PageFrame>
  );
}
