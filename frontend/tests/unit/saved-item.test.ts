// @vitest-environment jsdom
import { QueryClient } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TIME_LIMIT_MS } from "@/lib/api/client";
import {
  askedNow,
  askForItem,
  forgetAsked,
  keepCopy,
  keepNewest,
  loadCopy,
  savedItemQuery,
} from "@/lib/saved-item";

type Item = { id: string; version: number; name: string };

const KEY = ["item", "item-1"] as const;
const copy = (version: number, name = `Copy ${version}`): Item => ({
  id: "item-1",
  version,
  name,
});

/** A request whose answer the test gives when it wants. */
function late<T>() {
  let answer: (value: T) => void = () => {};
  let fail: (error: unknown) => void = () => {};
  const promise = new Promise<T>((resolve, reject) => {
    answer = resolve;
    fail = reject;
  });
  return { promise, answer, fail };
}

let client: QueryClient;

beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});

afterEach(() => {
  client.clear();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("keepNewest", () => {
  it("keeps the copy in memory when it is newer than the answer", () => {
    const newer = copy(3);
    expect(keepNewest(newer, copy(2, "Older"))).toBe(newer);
  });

  it("takes the answer when it is newer", () => {
    expect(keepNewest(copy(1), copy(2, "Newer"))).toEqual(copy(2, "Newer"));
  });

  it("keeps the same object when nothing changed", () => {
    const old = copy(2);
    expect(keepNewest(old, copy(2))).toBe(old);
  });
});

describe("keepCopy", () => {
  it("replaces the copy with the saved item", async () => {
    client.setQueryData(KEY, copy(1));
    await keepCopy(client, KEY, copy(2, "Saved"));
    expect(client.getQueryData(KEY)).toEqual(copy(2, "Saved"));
  });

  it("an older answer that arrives after the save never replaces the saved copy", async () => {
    // The request of the check ignores the cancel, so its answer does come back.
    const old = late<Item>();
    client.setQueryData(KEY, copy(1));
    const check = client.fetchQuery({
      ...savedItemQuery({ queryKey: KEY, queryFn: () => old.promise }),
      staleTime: 0,
    });
    check.catch(() => {});

    await keepCopy(client, KEY, copy(3, "Saved"));
    old.answer(copy(2, "Older answer"));
    await check.catch(() => {});

    expect(client.getQueryData(KEY)).toEqual(copy(3, "Saved"));
  });

  it("cancels the request still running for the item", async () => {
    const running = late<Item>();
    const check = client.fetchQuery({ queryKey: KEY, queryFn: () => running.promise });
    check.catch(() => {});

    await keepCopy(client, KEY, copy(2));

    expect(client.getQueryState(KEY)?.fetchStatus).toBe("idle");
  });
});

describe("askForItem and askedNow", () => {
  it("marks an item without a copy as asked, and asks the API once", async () => {
    const queryFn = vi.fn(async () => copy(1));
    askForItem(client, { queryKey: KEY, queryFn });

    expect(askedNow(KEY)).toBe(true);
    await vi.waitFor(() => expect(client.getQueryData(KEY)).toEqual(copy(1)));
    expect(queryFn).toHaveBeenCalledTimes(1);
    forgetAsked(KEY);
  });

  it("does not mark an item that already has a copy, and asks for it again", async () => {
    client.setQueryData(KEY, copy(1));
    const queryFn = vi.fn(async () => copy(2));
    askForItem(client, { queryKey: KEY, queryFn });

    expect(askedNow(KEY)).toBe(false);
    await vi.waitFor(() => expect(queryFn).toHaveBeenCalledTimes(1));
  });

  it("stops saying that an item was asked when the API time limit has passed", () => {
    vi.useFakeTimers();
    askForItem(client, { queryKey: KEY, queryFn: () => new Promise<Item>(() => {}) });

    vi.advanceTimersByTime(TIME_LIMIT_MS - 1);
    expect(askedNow(KEY)).toBe(true);
    vi.advanceTimersByTime(1);
    expect(askedNow(KEY)).toBe(false);
  });

  it("forgets an asked item when asked to", () => {
    askForItem(client, { queryKey: KEY, queryFn: () => new Promise<Item>(() => {}) });
    forgetAsked(KEY);
    expect(askedNow(KEY)).toBe(false);
  });

  it("keeps a failed request in the query for the page to read", async () => {
    const failure = new Error("down");
    askForItem(client, { queryKey: KEY, queryFn: () => Promise.reject(failure) });
    await vi.waitFor(() => expect(client.getQueryState(KEY)?.status).toBe("error"));
    expect(client.getQueryState(KEY)?.error).toBe(failure);
    forgetAsked(KEY);
  });

  it("writes nothing to localStorage or sessionStorage", async () => {
    const local = vi.spyOn(Storage.prototype, "setItem");
    askForItem(client, { queryKey: KEY, queryFn: async () => copy(1) });
    await vi.waitFor(() => expect(client.getQueryData(KEY)).toEqual(copy(1)));
    keepNewest(copy(1), copy(2));
    await keepCopy(client, KEY, copy(3));
    expect(local).not.toHaveBeenCalled();
    expect(sessionStorage.length + localStorage.length).toBe(0);
    forgetAsked(KEY);
  });
});

describe("loadCopy", () => {
  it("reads the API again even when the copy is fresh, and returns what it answers", async () => {
    client.setQueryData(KEY, copy(1));
    const queryFn = vi.fn(async () => copy(2, "Read again"));

    await expect(loadCopy(client, { queryKey: KEY, queryFn }, "ITEM_NOT_FOUND")).resolves.toEqual(
      copy(2, "Read again"),
    );
    expect(queryFn).toHaveBeenCalledTimes(1);
  });

  it("uses a new request, not one that was already running", async () => {
    const old = late<Item>();
    const running = client.fetchQuery({ queryKey: KEY, queryFn: () => old.promise });
    running.catch(() => {});
    const queryFn = vi.fn(async () => copy(2, "New request"));

    await expect(loadCopy(client, { queryKey: KEY, queryFn }, "ITEM_NOT_FOUND")).resolves.toEqual(
      copy(2, "New request"),
    );
    expect(queryFn).toHaveBeenCalledTimes(1);
  });

  it("keeps the copy when the saved version cannot be read", async () => {
    client.setQueryData(KEY, copy(1, "Kept"));
    const failure = { error: { code: "DATABASE_UNAVAILABLE" } };

    await expect(
      loadCopy(client, { queryKey: KEY, queryFn: () => Promise.reject(failure) }, "ITEM_NOT_FOUND"),
    ).rejects.toBe(failure);
    expect(client.getQueryData(KEY)).toEqual(copy(1, "Kept"));
  });

  it("rethrows the not found answer so that the page can take the item away", async () => {
    client.setQueryData(KEY, copy(1));
    const gone = { error: { code: "ITEM_NOT_FOUND" } };

    await expect(
      loadCopy(client, { queryKey: KEY, queryFn: () => Promise.reject(gone) }, "ITEM_NOT_FOUND"),
    ).rejects.toBe(gone);
  });
});
