"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect, useRef } from "react";
import { PageFrame } from "@/components/layout/page-frame";
import { DeletedMessage } from "@/components/shared/deleted-message";
import { useRetryFocus } from "@/hooks/use-retry-focus";
import { useRouter } from "@/lib/i18n/navigation";
import { askForItem } from "@/lib/saved-item";
import { FirstSteps } from "../components/first-steps";
import { ProfileStates } from "../components/profile-states";
import { profileQuery } from "../hooks/use-profile";
import { useProfiles } from "../hooks/use-profiles";
import { useResumes } from "../hooks/use-resumes";
import { deletedProfile, retriedProfile } from "../utils/just-saved";
import { waitFor } from "../utils/wait-for";

/** Opens the first profile. With none, says how to get one. */
export function ProfilesSection() {
  const t = useTranslations("ProfilesPage");
  const router = useRouter();
  const queryClient = useQueryClient();
  const profiles = useProfiles();
  const resumes = useResumes();

  const first = profiles.view.kind === "ready" ? profiles.view.items[0] : undefined;
  const retried = useRef(false);
  useEffect(() => {
    if (!first) return;
    if (retried.current) retriedProfile.keep(first);
    askForItem(queryClient, profileQuery(first.id));
    router.replace(`/profiles/${first.id}`);
  }, [first, router, queryClient]);

  const waiting = first ? ({ kind: "loading" } as const) : waitFor(profiles.view, resumes.view);

  function retry() {
    retried.current = true;
    if (profiles.view.kind !== "ready") profiles.retry();
    if (resumes.view.kind !== "ready") resumes.retry();
  }
  const { titleRef, tryAgain } = useRetryFocus(waiting?.kind ?? "ready", retry);

  return (
    <PageFrame title={waiting ? t("pendingTitle") : t("emptyTitle")} titleRef={titleRef}>
      {waiting ? (
        <ProfileStates state={waiting} loadingText={t("loadingList")} onRetry={tryAgain} />
      ) : (
        <>
          {/* With a profile left, its page says it: this one only passes by. */}
          <DeletedMessage handOver={deletedProfile} at="/profiles" titleRef={titleRef} />
          <FirstSteps hasCv={resumes.view.kind === "ready" && resumes.view.items.length > 0} />
        </>
      )}
    </PageFrame>
  );
}
