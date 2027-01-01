"use client";

import { type QueryKey, type UseQueryOptions, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";
import type { createHandOver } from "@/lib/hand-over";
import { type LoadState, loadState } from "@/lib/load-state";

export type SavedItemView<Item> = LoadState | { kind: "notFound" } | { kind: "ready"; item: Item };

type Options<Item extends { id: string }, Failure, Key extends QueryKey> = {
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

/** One saved item. The first answer of this visit is kept: later ones never replace the form. */
export function useSavedItem<Item extends { id: string }, Failure, Key extends QueryKey>(
  options: Options<Item, Failure, Key>,
) {
  const { id, handOver, notFoundCode, idPath } = options;
  const query = useQuery({
    ...options.query,
    // A new visit asks again, and nothing refreshes it behind the form.
    gcTime: 0,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  // An item that was just created is shown at once, from that answer.
  const [justSaved] = useState(() => handOver.peek(id));
  const [current, setCurrent] = useState(justSaved);
  if (query.data && !current) {
    setCurrent(query.data);
  }
  useEffect(() => handOver.forget(), [handOver]);

  /** No item has this id, or the address does not even hold an id. */
  function isNotFound(error: unknown): boolean {
    const body = (error as Partial<ErrorResponse> | null)?.error;
    if (body?.code === notFoundCode) return true;
    return (
      body?.code === "INVALID_REQUEST" &&
      Boolean(body.details?.some((detail) => detail.field === idPath))
    );
  }

  let view: SavedItemView<Item>;
  if (current) {
    view = { kind: "ready", item: current };
  } else if (query.isError && isNotFound(query.error)) {
    view = { kind: "notFound" };
  } else {
    view = loadState(query) ?? { kind: "loading" };
  }

  return {
    view,
    retry: () => query.refetch(),
    /** After a save, or after loading the saved version. */
    replace: setCurrent,
    justSaved: Boolean(justSaved),
  };
}
