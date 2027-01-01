"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { UseFormReturn } from "react-hook-form";
import { useSaveForm } from "@/hooks/use-save-form";
import { apiClient } from "@/lib/api/client";
import {
  listSearchProfilesSearchProfilesGetQueryKey,
  reviseSearchProfileSearchProfilesProfileIdRevisePostMutation,
  saveSearchProfileSearchProfilesPostMutation,
} from "@/lib/api/generated/@tanstack/react-query.gen";
import type { SearchProfileResponse } from "@/lib/api/generated/types.gen";
import { keepCopy, loadCopy } from "@/lib/saved-item";
import type { ProfileFormValues } from "../types/profile-form";
import { checkProfile } from "../utils/form-schema";
import { saveProblem } from "../utils/save-problem";
import { addDrafts, type Lists, toRequest } from "../utils/to-request";
import { profileQuery } from "./use-profile";

type Options = {
  form: UseFormReturn<ProfileFormValues>;
  /** The profile as it was last read or saved. A new one has none. */
  saved?: SearchProfileResponse;
  lists: Lists;
  onSaved: (profile: SearchProfileResponse) => void;
  onRejected: (paths: string[]) => void;
  onLoaded: (profile: SearchProfileResponse) => void;
  /** What checking for changes found, and what to do about it in a form without changes. */
  newer?: SearchProfileResponse;
  gone?: boolean;
  /** The item is being deleted, or was. */
  locked?: boolean;
  onNewer?: (profile: SearchProfileResponse) => void;
  onGone?: () => void;
};

export function useSaveProfile({
  form,
  saved,
  lists,
  onSaved,
  onRejected,
  onLoaded,
  ...latest
}: Options) {
  const queryClient = useQueryClient();

  // The tabs and their order. Also when the person has left the form by the time the answer comes.
  const refreshList = () =>
    queryClient.invalidateQueries({
      queryKey: listSearchProfilesSearchProfilesGetQueryKey({ client: apiClient }),
    });
  // The saved item replaces the copy in memory, also after the person has left.
  const keep = async (profile: SearchProfileResponse) => {
    await keepCopy(queryClient, profileQuery(profile.id).queryKey, profile);
    await refreshList();
  };
  const create = useMutation({
    ...saveSearchProfileSearchProfilesPostMutation({ client: apiClient }),
    onSuccess: keep,
  });
  const revise = useMutation({
    ...reviseSearchProfileSearchProfilesProfileIdRevisePostMutation({ client: apiClient }),
    onSuccess: keep,
  });

  return useSaveForm<ProfileFormValues, SearchProfileResponse>({
    ...latest,
    dirty: form.formState.isDirty,
    form,
    check: (values) => checkProfile(addDrafts(values, lists)),
    send: (values, { onSuccess, onRefused, onSettled }) => {
      const sent = addDrafts(values, lists);
      // These callbacks do not run if the person has left the page by then.
      const callbacks = {
        onSuccess,
        onError: (error: unknown) => onRefused(saveProblem(error, sent)),
        onSettled,
      };
      const body = toRequest(sent);
      if (saved) {
        revise.mutate(
          { path: { profile_id: saved.id }, body: { ...body, version: saved.version } },
          callbacks,
        );
      } else {
        create.mutate({ body }, callbacks);
      }
    },
    sending: create.isPending || revise.isPending,
    load:
      saved && (() => loadCopy(queryClient, profileQuery(saved.id), "SEARCH_PROFILE_NOT_FOUND")),
    notFoundCode: "SEARCH_PROFILE_NOT_FOUND",
    onSaved,
    onRejected,
    onLoaded,
  });
}
