import { type LoadState, loadState } from "@/lib/load-state";

type Query<Item> = Parameters<typeof loadState>[0] & {
  data: Item[] | undefined;
  refetch: () => unknown;
};

export type ListView<Item> = LoadState | { kind: "ready"; items: Item[] };

/** A list from the API. Once it has arrived, a later refresh that fails does not take it away. */
export function listView<Item>(query: Query<Item>) {
  const view: ListView<Item> = query.data
    ? { kind: "ready", items: query.data }
    : (loadState(query) ?? { kind: "loading" });

  return { view, retry: () => query.refetch() };
}
