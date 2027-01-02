"use client";

import { useMutation, useMutationState, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api/client";
import {
  markOfferOffersOfferIdMarkPost,
  markOffersOffersMarkPost,
} from "@/lib/api/generated/sdk.gen";
import type { OfferResponse, ProfileOffersResponse } from "@/lib/api/generated/types.gen";
import { MARK_LIMIT } from "../constants/views";
import { applyMark, chunks, type Mark } from "../utils/marks";

const MARK_KEY = ["mark-offer"];
// The names that the generated client gives to the queries.
const LISTS = [{ _id: "listProfileOffersSearchProfilesProfileIdOffersGet" }];
const OFFER = "loadOfferOffersOfferIdGet";

type Answer = { changed: string[]; saved: string[] };

async function send(mark: Mark): Promise<Answer> {
  // An undo takes back what its mark changed, and nothing of one that failed.
  const ids = mark.undoOf
    ? mark.undoOf.failed
      ? []
      : (mark.undoOf.changed ?? mark.ids)
    : mark.ids;
  const profile = mark.status === "new" ? { profile_id: mark.profileId } : {};
  const answer: Answer = { changed: [], saved: [] };

  if (mark.several && (mark.status === "new" || mark.status === "dismissed")) {
    for (const piece of chunks(ids, MARK_LIMIT)) {
      const { data } = await markOffersOffersMarkPost({
        client: apiClient,
        body: { offer_ids: piece, status: mark.status, ...profile },
        throwOnError: true,
      });
      answer.changed.push(...data.changed_ids);
      answer.saved.push(...data.saved_ids);
    }
    return answer;
  }
  for (const id of ids) {
    const { data } = await markOfferOffersOfferIdMarkPost({
      client: apiClient,
      path: { offer_id: id },
      body: { status: mark.status, ...profile },
      throwOnError: true,
    });
    answer.changed.push(id);
    if (mark.status === "new" && data.status === "saved") answer.saved.push(id);
  }
  return answer;
}

type Options = {
  onSaved: (mark: Mark, answer: Answer) => void;
  onFailed: (mark: Mark) => void;
};

/**
 * Sends the marks one after another. The ones that are not answered yet are drawn on top of
 * what was read, so a failed one leaves no trace, whatever else was marked or read meanwhile.
 */
export function useMarks({ onSaved, onFailed }: Options) {
  const queryClient = useQueryClient();
  const readAgain = () => {
    // Not waited for: the mark is already on screen.
    void queryClient.invalidateQueries({ queryKey: LISTS });
    void queryClient.invalidateQueries({ queryKey: [{ _id: OFFER }] });
  };

  const mutation = useMutation({
    mutationKey: MARK_KEY,
    scope: { id: "offer-marks" },
    mutationFn: send,
    onSuccess: async (answer, mark) => {
      mark.changed = answer.changed;
      // A list on its way may be older than this mark.
      await queryClient.cancelQueries({ queryKey: LISTS });
      const status = (id: string) => (answer.saved.includes(id) ? "saved" : mark.status);
      queryClient.setQueriesData<ProfileOffersResponse>({ queryKey: LISTS }, (data) => {
        if (!data) return data;
        if (mark.restore && answer.saved.length === 0) return applyMark(data, mark);
        return answer.changed.reduce(
          (list, id) =>
            applyMark(list, { ...mark, restore: undefined, ids: [id], status: status(id) }),
          data,
        );
      });
      for (const id of answer.changed) {
        queryClient.setQueriesData<OfferResponse>(
          { predicate: ({ queryKey }) => (queryKey[0] as { _id?: string })._id === OFFER },
          (offer) =>
            offer?.id === id ? { ...offer, status: status(id), status_changed_at: mark.at } : offer,
        );
      }
      readAgain();
      onSaved(mark, answer);
    },
    onError: (_error, mark) => {
      mark.failed = true;
      readAgain();
      onFailed(mark);
    },
  });

  const pending = useMutationState({
    filters: { mutationKey: MARK_KEY, status: "pending" },
    select: (running) => running.state.variables as Mark,
  });

  return { send: (mark: Mark) => mutation.mutate(mark), pending };
}
