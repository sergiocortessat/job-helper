"use client";

import {
  type QueryKey,
  type UseQueryOptions,
  useIsMutating,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { type RefObject, useEffect, useEffectEvent, useState } from "react";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";
import type { createHandOver } from "@/lib/hand-over";
import { type LoadState, loadState } from "@/lib/load-state";
import { askedNow, deleteKey, forgetAsked, isDeleted, savedItemQuery } from "@/lib/saved-item";

export type SavedItemView<Item> = LoadState | { kind: "notFound" } | { kind: "ready"; item: Item };

/** What is known about changes made to the item of a form since the form was filled. */
export type ItemCheck<Item> = {
  /** "retrying" is the check that "Try again" asked for. */
  state: "idle" | "checking" | "failed" | "retrying";
  /** A later version than the one in the form. */
  newer?: Item;
  /** The API no longer finds the item of the form. */
  gone: boolean;
  retry: () => void;
  /** Takes the gone item off the page. */
  drop: () => void;
};

/** Takes a gone item off the page, for a form of it that has nothing left to keep. */
export function leaveGone(check: ItemCheck<unknown>, titleRef: RefObject<HTMLElement | null>) {
  // The form and its notices go away with whatever has the focus in them.
  if (document.querySelector("main")?.contains(document.activeElement)) titleRef.current?.focus();
  check.drop();
}

type Options<Item extends { id: string; version: number }, Failure, Key extends QueryKey> = {
  id: string;
  /** How to read the item from the API. */
  query: UseQueryOptions<Item, Failure, Item, Key>;
  /** Where the page that created it left it. */
  handOver: ReturnType<typeof createHandOver<Item>>;
  /** The error code of the API when no item has this id. */
  notFoundCode: string;
  /** The field of the API's error when the address does not even hold an id. */
  idPath: string;
};

/**
 * One saved item. The form starts from the copy in memory, if there is one, and the API is asked
 * again on each visit. A later answer is only reported: the form decides what to do with it.
 */
export function useSavedItem<
  Item extends { id: string; version: number },
  Failure,
  Key extends QueryKey,
>(options: Options<Item, Failure, Key>) {
  const { id, handOver, notFoundCode, idPath } = options;
  const queryClient = useQueryClient();
  // An item that was just created is shown at once, from that answer, and is not asked again.
  const [justSaved] = useState(() => handOver.peek(id));
  // The same for one that a tap has just asked for: it is not asked twice, also when it failed.
  const [asked] = useState(() => askedNow(options.query.queryKey));
  // Draws this again when a deletion of the item ends, to see whether it is gone.
  useIsMutating({ mutationKey: deleteKey(id) });
  const deleted = isDeleted(queryClient, options.query.queryKey);
  const query = useQuery({
    ...savedItemQuery(options.query),
    enabled: !deleted,
    refetchOnMount: justSaved || asked ? false : "always",
    retryOnMount: !(justSaved || asked),
    // Nothing else checks behind the form.
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  // The item that the form was filled from.
  const [current, setCurrent] = useState(() => justSaved ?? query.data);
  if (query.data && !current) {
    setCurrent(query.data);
  }
  useEffect(() => handOver.forget(), [handOver]);
  const forgetTap = useEffectEvent(() => forgetAsked(options.query.queryKey));
  useEffect(() => forgetTap(), []);
  const [dropped, setDropped] = useState(false);
  const [retried, setRetried] = useState(false);

  /** No item has this id, or the address does not even hold an id. */
  function isNotFound(error: unknown): boolean {
    const body = (error as Partial<ErrorResponse> | null)?.error;
    if (body?.code === notFoundCode) return true;
    return (
      body?.code === "INVALID_REQUEST" &&
      Boolean(body.details?.some((detail) => detail.field === idPath))
    );
  }

  // On leaving, forget what is not worth drawing again: an item that is gone, or only an error.
  const forgetUseless = useEffectEvent(() => {
    const { queryKey } = options.query;
    const state = queryClient.getQueryState(queryKey);
    if (state?.status !== "error") return;
    if (state.data === undefined || isNotFound(state.error)) {
      queryClient.removeQueries({ queryKey, exact: true });
    }
  });
  useEffect(() => () => forgetUseless(), []);

  let view: SavedItemView<Item>;
  if (dropped) {
    view = { kind: "notFound" };
  } else if (current) {
    // Also a deleted one: the page that deletes it keeps its form until it moves.
    view = { kind: "ready", item: current };
  } else if (deleted || (query.isError && isNotFound(query.error))) {
    view = { kind: "notFound" };
  } else {
    view = loadState(query) ?? { kind: "loading" };
  }

  const gone = Boolean(current) && (deleted || (query.isError && isNotFound(query.error)));
  let state: ItemCheck<Item>["state"] = "idle";
  if (current && query.isFetching) {
    state = retried && query.isError ? "retrying" : "checking";
  } else if (current && query.isError && !gone) {
    state = "failed";
  }

  const check: ItemCheck<Item> = {
    state,
    newer: current && query.data && query.data.version > current.version ? query.data : undefined,
    gone,
    retry: () => {
      setRetried(true);
      query.refetch().finally(() => setRetried(false));
    },
    drop: () => setDropped(true),
  };

  return {
    view,
    check,
    retry: () => query.refetch(),
    /** After a save, or after loading the saved version. */
    replace: setCurrent,
    justSaved: Boolean(justSaved),
  };
}
