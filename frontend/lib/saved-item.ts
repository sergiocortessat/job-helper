// The copy in memory of one saved item. Every request of an item goes through here, so that an
// answer that arrives late never replaces a later version.
import {
  type FetchQueryOptions,
  hashKey,
  type QueryClient,
  type QueryKey,
  replaceEqualDeep,
} from "@tanstack/react-query";
import { TIME_LIMIT_MS } from "@/lib/api/client";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";

type Saved = { version: number };

/** The later of two copies. An unchanged one stays the same object. */
export function keepNewest(old: unknown, next: unknown): unknown {
  const before = old as Saved | undefined;
  if (before && before.version > (next as Saved).version) return before;
  return replaceEqualDeep(before, next);
}

/** The query of one saved item. */
export function savedItemQuery<Query extends object>(query: Query) {
  return { ...query, structuralSharing: keepNewest };
}

/** Keeps an item that the API has just saved. A request still running would bring an older one. */
export async function keepCopy(client: QueryClient, queryKey: QueryKey, item: Saved) {
  await client.cancelQueries({ queryKey, exact: true });
  client.setQueryData(queryKey, (old: unknown) => keepNewest(old, item));
}

// The items deleted in this tab: their keys only, nothing of their content.
const deleted = new WeakMap<QueryClient, Set<string>>();

export function isDeleted(client: QueryClient, queryKey: QueryKey): boolean {
  return deleted.get(client)?.has(hashKey(queryKey)) ?? false;
}

/** The mutation that deletes one item, so every page of the item knows that it is running. */
export const deleteKey = (id: string) => ["delete", id];

/** Takes an item that no longer exists out of memory and out of its list. */
export async function forgetDeleted(
  client: QueryClient,
  queryKey: QueryKey,
  listKey: QueryKey,
  id: string,
) {
  // Recorded before it is removed: a page that draws it again must not ask for it.
  deleted.set(client, (deleted.get(client) ?? new Set()).add(hashKey(queryKey)));
  forgetAsked(queryKey);
  client.removeQueries({ queryKey, exact: true });
  // A list that is already on its way may still hold the item.
  await client.cancelQueries({ queryKey: listKey });
  client.setQueryData(listKey, (rows: { id: string }[] | undefined) =>
    rows?.filter((row) => row.id !== id),
  );
  // Not waited for: the row is already gone.
  void client.invalidateQueries({ queryKey: listKey });
}

// The items asked for on a tap, whose page has not opened yet: when each one was asked.
const asked = new Map<string, number>();

/** Asks for an item at the same time as its page, which then does not ask again. */
export function askForItem<Item, Failure, Key extends QueryKey>(
  client: QueryClient,
  query: FetchQueryOptions<Item, Failure, Item, Key>,
) {
  if (isDeleted(client, query.queryKey)) return;
  // An item with a copy is drawn from it, and its page checks it as on any other visit.
  if (client.getQueryData(query.queryKey) === undefined) {
    asked.set(hashKey(query.queryKey), Date.now());
  } else {
    forgetAsked(query.queryKey);
  }
  // A failure stays in the query, where the page reads it.
  void client.prefetchQuery(savedItemQuery(query));
}

/** Whether a tap has just asked for this item. An older answer is not worth keeping from asking. */
export function askedNow(queryKey: QueryKey): boolean {
  const at = asked.get(hashKey(queryKey));
  return at !== undefined && Date.now() - at < TIME_LIMIT_MS;
}

export function forgetAsked(queryKey: QueryKey) {
  asked.delete(hashKey(queryKey));
}

/**
 * Reads the saved version again, never from a request that was already running. When it cannot be
 * read, the form says so, and the copy is left without an error for the check to report too.
 */
export async function loadCopy<Item, Failure, Key extends QueryKey>(
  client: QueryClient,
  query: FetchQueryOptions<Item, Failure, Item, Key>,
  notFoundCode: string,
): Promise<Item> {
  const queryKey: QueryKey = query.queryKey;
  await client.cancelQueries({ queryKey, exact: true });
  try {
    return await client.fetchQuery({ ...savedItemQuery(query), staleTime: 0 });
  } catch (error) {
    // A gone item keeps its error: its page takes it away.
    if ((error as Partial<ErrorResponse>)?.error?.code !== notFoundCode) {
      client.setQueryData(queryKey, client.getQueryData(queryKey));
    }
    throw error;
  }
}
