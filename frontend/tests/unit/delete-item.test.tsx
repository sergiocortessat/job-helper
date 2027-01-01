// @vitest-environment jsdom
// Deleting a saved profile or CV: the button and its question, the versions sent, the CV in use,
// the refusals, the lock while it runs, the move after success, and what stays in the browser.
import { QueryClient, QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { profileQuery } from "@/features/profiles/hooks/use-profile";
import { NewProfileSection } from "@/features/profiles/sections/new-profile-section";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import { ProfilesSection } from "@/features/profiles/sections/profiles-section";
import { deletedProfile } from "@/features/profiles/utils/just-saved";
import { resumeQuery } from "@/features/resumes/hooks/use-resume";
import { ResumeSection } from "@/features/resumes/sections/resume-section";
import { ResumesSection } from "@/features/resumes/sections/resumes-section";
import { deletedResume } from "@/features/resumes/utils/just-saved";
import { apiClient } from "@/lib/api/client";
import {
  listResumesResumesGetOptions,
  listResumesResumesGetQueryKey,
  listSearchProfilesSearchProfilesGetOptions,
  listSearchProfilesSearchProfilesGetQueryKey,
} from "@/lib/api/generated/@tanstack/react-query.gen";
import { QueryProvider } from "@/providers/query-provider";
import en from "../../locales/en.json" with { type: "json" };
import { deferred, json, requestsOf, routes, writesOf } from "./helpers/fetch-steps";
import { router } from "./helpers/navigation-mock";
import { profileOf, summaryOf } from "./helpers/profile-fixtures";
import { stubBrowser } from "./helpers/render";
import { copyOf, SAMPLE_RESUME } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

// Fictional, and distinctive enough to find in any storage or log.
const NAME = "Data roles in Europe";
const TYPED = "Draft wording not saved";
const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const noContent = () => new Response(null, { status: 204 });
const problem = (status: number, code: string) =>
  json(status, { error: { code, message: code, details: [] } });

type Kind = {
  label: string;
  id: string;
  itemUrl: string;
  item: () => Record<string, unknown> & { version: number; name: string };
  ui: () => ReactNode;
  read: string;
  del: string;
  list: string;
  listKey: readonly unknown[];
  queryKey: readonly unknown[];
  destination: "/profiles" | "/cvs";
  texts: "ProfileDelete" | "ResumeDelete";
  nameLabel: string;
  notFound: string;
  changed: string;
  emptyPage: ReactNode;
};

const PROFILE: Kind = {
  label: "a profile",
  id: "profile-1",
  itemUrl: "/profiles/profile-1",
  item: () => profileOf({ name: NAME }),
  ui: () => <ProfileSection id="profile-1" />,
  read: "GET /search-profiles/profile-1",
  del: "DELETE /search-profiles/profile-1",
  list: "GET /search-profiles",
  listKey: listSearchProfilesSearchProfilesGetQueryKey({ client: apiClient }),
  queryKey: profileQuery("profile-1").queryKey,
  destination: "/profiles",
  texts: "ProfileDelete",
  nameLabel: "Profile name",
  notFound: "SEARCH_PROFILE_NOT_FOUND",
  changed: "SEARCH_PROFILE_CHANGED",
  emptyPage: <ProfilesSection />,
};

const CV: Kind = {
  label: "a CV",
  id: "resume-1",
  itemUrl: "/cvs/resume-1",
  item: () => copyOf({ ...SAMPLE_RESUME, name: NAME }),
  ui: () => <ResumeSection id="resume-1" />,
  read: "GET /resumes/resume-1",
  del: "DELETE /resumes/resume-1",
  list: "GET /resumes",
  listKey: listResumesResumesGetQueryKey({ client: apiClient }),
  queryKey: resumeQuery("resume-1").queryKey,
  destination: "/cvs",
  texts: "ResumeDelete",
  nameLabel: "Name",
  notFound: "RESUME_NOT_FOUND",
  changed: "RESUME_CHANGED",
  emptyPage: <ResumesSection />,
};

const KINDS = [PROFILE, CV] as const;

/** The page with the messages and the query client of the tests. */
function withClient(client: QueryClient, ui: ReactNode) {
  return (
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <QueryClientProvider client={client}>{ui}</QueryClientProvider>
    </NextIntlClientProvider>
  );
}

function newClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
}

/** A visit to one item, with the answers its page needs. `table` replaces any of them. */
function openPage(kind: Kind, table: Parameters<typeof routes>[0] = {}) {
  const fetchMock = routes({
    [kind.read]: () => json(200, kind.item()),
    "GET /resumes": () =>
      json(200, [
        { id: "resume-1", name: NAME },
        { id: "resume-2", name: "Other CV" },
      ]),
    "GET /search-profiles": () => json(200, []),
    ...table,
  });
  const client = newClient();
  const view = render(withClient(client, kind.ui()));
  return { fetchMock, client, view };
}

/** The version that each DELETE of the page sent. */
function deletesOf(fetchMock: ReturnType<typeof routes>) {
  return fetchMock.mock.calls
    .map(([input, init]) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      const method =
        init?.method ?? (typeof input === "string" || input instanceof URL ? "GET" : input.method);
      return { method, version: new URL(url).searchParams.get("version") };
    })
    .filter(({ method }) => method === "DELETE")
    .map(({ version }) => ({ version }));
}

/** The ids of the rows that the list of this kind holds in memory. */
function rowIdsOf(client: QueryClient, kind: Kind): string[] {
  const rows = (client.getQueryData(kind.listKey) ?? []) as { id: string }[];
  return rows.map(({ id }) => id);
}

/** What the list answers after the deletion: the other item only. */
const REMAINING = {
  "GET /search-profiles": () => json(200, [summaryOf(profileOf({ id: "other-1", name: "Other" }))]),
  "GET /resumes": () => json(200, [{ id: "resume-2", name: "Other CV" }]),
};

/** Presses the page button, and returns the dialog of the question. */
async function askToDelete(kind: Kind) {
  fireEvent.click(await screen.findByRole("button", { name: en[kind.texts].button }));
  return screen.getByRole("alertdialog");
}

/** Presses the confirm button of the question. */
function confirm(kind: Kind) {
  const dialog = screen.getByRole("alertdialog");
  fireEvent.click(within(dialog).getByRole("button", { name: en[kind.texts].button }));
}

const field = (kind: Kind) => screen.getByLabelText(kind.nameLabel) as HTMLInputElement;

beforeEach(() => {
  stubBrowser(true);
  window.history.replaceState({}, "", "/");
  router.replace.mockClear();
  // A hand-over that an earlier test left behind would show its message here.
  deletedProfile.forget();
  deletedResume.forget();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** A button that stays focusable while disabled has `aria-disabled` and not `disabled`. */
const isDisabled = (button: HTMLElement) => button.getAttribute("aria-disabled") === "true";

describe.each(KINDS)("the delete button and its question for $label", (kind) => {
  it("shows the button on a saved item", async () => {
    openPage(kind);
    expect(await screen.findByRole("button", { name: en[kind.texts].button })).toBeTruthy();
  });

  it("names the saved name in the question, not what was typed", async () => {
    openPage(kind);
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    const dialog = await askToDelete(kind);
    expect(dialog.textContent).toContain(NAME);
    expect(dialog.textContent).not.toContain(TYPED);
  });

  it("adds the sentence about unsaved changes only when there are some", async () => {
    openPage(kind);
    const clean = await askToDelete(kind);
    expect(clean.textContent).not.toContain(en.Delete.lost);
    fireEvent.click(within(clean).getByRole("button", { name: en.Delete.cancel }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());

    fireEvent.change(field(kind), { target: { value: TYPED } });
    const dirty = await askToDelete(kind);
    expect(dirty.textContent).toContain(en.Delete.lost);
  });

  it.each(["Cancel", "Escape"])(
    "%s deletes nothing and gives the focus back to the button that opened it",
    async (way) => {
      const { fetchMock } = openPage(kind);
      const button = await screen.findByRole("button", { name: en[kind.texts].button });
      fireEvent.click(button);
      if (way === "Cancel") {
        fireEvent.click(
          within(screen.getByRole("alertdialog")).getByRole("button", { name: en.Delete.cancel }),
        );
      } else {
        fireEvent.keyDown(screen.getByRole("alertdialog"), { key: "Escape" });
      }
      await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
      expect(writesOf(fetchMock)).toEqual([]);
      expect(document.activeElement).toBe(button);
    },
  );

  it("gives the danger look only to the confirm button", async () => {
    openPage(kind);
    const dialog = await askToDelete(kind);
    const cancel = within(dialog).getByRole("button", { name: en.Delete.cancel });
    const confirmButton = within(dialog).getByRole("button", { name: en[kind.texts].button });
    expect(confirmButton.className).toContain("text-destructive");
    expect(cancel.className).not.toContain("text-destructive");
  });
});

describe.each(KINDS)("the version sent and the presses for $label", (kind) => {
  it("sends the version of when the question opened, also if a newer one arrives behind it", async () => {
    let version = 1;
    const { fetchMock, client } = openPage(kind, {
      [kind.read]: () => json(200, { ...kind.item(), version }),
      [kind.del]: noContent,
    });
    await askToDelete(kind);
    version = 2;
    await act(() => client.refetchQueries({ queryKey: kind.queryKey }));
    confirm(kind);
    await waitFor(() => expect(deletesOf(fetchMock)).toEqual([{ version: "1" }]));
  });

  it("sends one request when the confirm button is pressed twice", async () => {
    const { fetchMock } = openPage(kind, { [kind.del]: () => new Promise<Response>(() => {}) });
    const dialog = await askToDelete(kind);
    const confirmButton = within(dialog).getByRole("button", { name: en[kind.texts].button });
    fireEvent.click(confirmButton);
    fireEvent.click(confirmButton);
    await pause(10);
    expect(deletesOf(fetchMock)).toHaveLength(1);
  });
});

describe("a CV in use", () => {
  const inUse = () => problem(409, "RESUME_IN_USE");
  const profile = (id: string, name: string, resumeId: string) =>
    summaryOf(profileOf({ id, name, resume_id: resumeId }));

  it("says that one profile uses it, with its name as a link to its page", async () => {
    openPage(CV, {
      [CV.del]: inUse,
      "GET /search-profiles": () =>
        json(200, [
          profile("profile-2", "Profile Alpha", "resume-1"),
          profile("profile-3", "Profile Beta", "resume-2"),
        ]),
    });
    await askToDelete(CV);
    confirm(CV);
    expect(await screen.findByRole("heading", { name: en.Delete.inUse.heading })).toBeTruthy();
    expect(screen.getByText(/This profile uses it\./)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Profile Alpha" }).getAttribute("href")).toBe(
      "/profiles/profile-2",
    );
  });

  it("says that several profiles use it, and lists only the profiles of this CV", async () => {
    openPage(CV, {
      [CV.del]: inUse,
      "GET /search-profiles": () =>
        json(200, [
          profile("profile-2", "Profile Alpha", "resume-1"),
          profile("profile-3", "Profile Gamma", "resume-1"),
          profile("profile-4", "Profile Beta", "resume-2"),
        ]),
    });
    await askToDelete(CV);
    confirm(CV);
    await screen.findByRole("link", { name: "Profile Alpha" });
    expect(screen.getByRole("link", { name: "Profile Gamma" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Profile Beta" })).toBeNull();
    expect(screen.getByText(/These profiles use it\./)).toBeTruthy();
  });

  it("says the names could not be loaded, with no link, when the list fails", async () => {
    openPage(CV, {
      [CV.del]: inUse,
      "GET /search-profiles": () => Promise.reject(new TypeError("Failed to fetch")),
    });
    await askToDelete(CV);
    confirm(CV);
    expect(await screen.findByText(en.Delete.inUse.namesFailed)).toBeTruthy();
    const notice = screen.getByRole("region", { name: en.Delete.inUse.heading });
    expect(within(notice).queryAllByRole("link")).toHaveLength(0);
  });

  it("says that no profile uses it now when none of the list does", async () => {
    openPage(CV, {
      [CV.del]: inUse,
      "GET /search-profiles": () => json(200, [profile("profile-2", "Profile Alpha", "resume-2")]),
    });
    await askToDelete(CV);
    confirm(CV);
    expect(await screen.findByText(en.Delete.inUse.noneNow)).toBeTruthy();
    const notice = screen.getByRole("region", { name: en.Delete.inUse.heading });
    expect(within(notice).queryAllByRole("link")).toHaveLength(0);
  });
});

describe.each(KINDS)("the notice after a refusal for $label", (kind) => {
  it("a changed item: says so, nothing was deleted, keeps the typed text, and takes the focus", async () => {
    openPage(kind, { [kind.del]: () => problem(409, kind.changed) });
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    await askToDelete(kind);
    confirm(kind);
    const heading = await screen.findByRole("heading", { name: en[kind.texts].changed.heading });
    expect(screen.getByText(en[kind.texts].changed.text)).toBeTruthy();
    expect(document.activeElement).toBe(heading.closest("section"));
    expect(field(kind).value).toBe(TYPED);
  });

  it("loads the saved version after a changed answer", async () => {
    const saved = { ...kind.item(), name: "Saved elsewhere" };
    openPage(kind, {
      [kind.read]: [() => json(200, kind.item()), () => json(200, saved)],
      [kind.del]: () => problem(409, kind.changed),
    });
    await askToDelete(kind);
    confirm(kind);
    fireEvent.click(await screen.findByRole("button", { name: en.Delete.load }));
    await waitFor(() => expect(field(kind).value).toBe("Saved elsewhere"));
  });

  it("a gone item: says it no longer exists", async () => {
    openPage(kind, { [kind.del]: () => problem(404, kind.notFound) });
    await askToDelete(kind);
    confirm(kind);
    expect(await screen.findByRole("heading", { name: en[kind.texts].gone.heading })).toBeTruthy();
  });

  it("no answer, then a second try that finds nothing: the second one says it no longer exists", async () => {
    openPage(kind, {
      [kind.del]: [
        () => Promise.reject(new TypeError("Failed to fetch")),
        () => problem(404, kind.notFound),
      ],
    });
    await askToDelete(kind);
    confirm(kind);
    expect(await screen.findByRole("heading", { name: en.Delete.noAnswerHeading })).toBeTruthy();
    expect(screen.getByText(en[kind.texts].noAnswerText)).toBeTruthy();
    await askToDelete(kind);
    confirm(kind);
    expect(await screen.findByRole("heading", { name: en[kind.texts].gone.heading })).toBeTruthy();
  });

  it("the database does not answer: says that nothing was deleted", async () => {
    openPage(kind, { [kind.del]: () => problem(503, "DATABASE_UNAVAILABLE") });
    await askToDelete(kind);
    confirm(kind);
    expect(
      await screen.findByRole("heading", { name: en.Delete.databaseDown.heading }),
    ).toBeTruthy();
    expect(screen.getByText(en.Delete.databaseDown.text)).toBeTruthy();
  });

  it("any other failure: says that the item may not have been deleted", async () => {
    openPage(kind, { [kind.del]: () => problem(500, "INTERNAL") });
    await askToDelete(kind);
    confirm(kind);
    expect(await screen.findByRole("heading", { name: en.Delete.unknownHeading })).toBeTruthy();
    expect(screen.getByText(en[kind.texts].unknownText)).toBeTruthy();
  });
});

describe.each(KINDS)("the page while it deletes, for $label", (kind) => {
  it("sends one request while it runs, and saving sends nothing", async () => {
    const { fetchMock } = openPage(kind, { [kind.del]: () => new Promise<Response>(() => {}) });
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    await askToDelete(kind);
    confirm(kind);
    await pause(10);
    // The save button is still there while it deletes: pressing it must not save.
    const save = screen.getByRole("button", {
      name: kind === PROFILE ? en.ProfileForm.bar.save : en.ResumeForm.bar.save,
    });
    fireEvent.click(save);
    await pause(10);
    expect(deletesOf(fetchMock)).toHaveLength(1);
    expect(writesOf(fetchMock).filter(({ method }) => method !== "DELETE")).toEqual([]);
  });

  it("the name field cannot be edited while it runs", async () => {
    openPage(kind, { [kind.del]: () => new Promise<Response>(() => {}) });
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(field(kind).readOnly || field(kind).disabled).toBe(true));
  });
});

describe.each(KINDS)("after deleting, for $label", (kind) => {
  it("moves to the page of its kind", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    openPage(kind, { [kind.del]: noContent });
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith(kind.destination));
    expect(router.replace).toHaveBeenCalledTimes(1);
  });

  it("the last one: the page that opens says it was deleted, once, with the focus on its title", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const { client } = openPage(kind, {
      [kind.del]: noContent,
      [kind.list]: () => json(200, []),
      "GET /resumes": () => json(200, []),
    });
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(router.replace).toHaveBeenCalled());
    cleanup();
    render(withClient(client, kind.emptyPage));
    const message = `“${NAME}” was deleted.`;
    expect(await screen.findByText(message)).toBeTruthy();
    expect(screen.getAllByText(message)).toHaveLength(1);
    const title = screen.getByRole("heading", { level: 1 });
    expect(document.activeElement).toBe(title);
  });

  it("removes its row from the list at once, and the list asked again has no row of it", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const { client } = openPage(kind, { ...REMAINING, [kind.del]: noContent });
    client.setQueryData(
      kind.listKey,
      kind === PROFILE
        ? [summaryOf(profileOf()), summaryOf(profileOf({ id: "other-1" }))]
        : [
            { id: kind.id, name: NAME },
            { id: "other-1", name: "Other" },
          ],
    );
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(rowIdsOf(client, kind)).not.toContain(kind.id));
    expect(rowIdsOf(client, kind)).toContain("other-1");
  });

  it("asks nothing about it again: its address says it does not exist, with no request", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const first = openPage(kind, { [kind.del]: noContent });
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(router.replace).toHaveBeenCalled());
    cleanup();

    const before = requestsOf(first.fetchMock).filter(({ path }) =>
      path.endsWith(`/${kind.id}`),
    ).length;
    render(withClient(first.client, kind.ui()));
    expect(
      await screen.findByRole("heading", {
        name: kind === PROFILE ? en.ProfilesPage.notFoundTitle : en.ResumePage.notFoundTitle,
      }),
    ).toBeTruthy();
    const after = requestsOf(first.fetchMock).filter(({ path }) =>
      path.endsWith(`/${kind.id}`),
    ).length;
    expect(after).toBe(before);
  });
});

describe.each(KINDS)("the person left before the answer, for $label", (kind) => {
  it("moves nobody and shows no message later, and drops the copy and the row", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    let answer: (response: Response) => void = () => {};
    const { view, client, fetchMock } = openPage(kind, {
      ...REMAINING,
      [kind.del]: () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    });
    client.setQueryData(
      kind.listKey,
      kind === PROFILE
        ? [summaryOf(profileOf()), summaryOf(profileOf({ id: "other-1" }))]
        : [
            { id: kind.id, name: NAME },
            { id: "other-1", name: "Other" },
          ],
    );
    await askToDelete(kind);
    confirm(kind);
    // The request is sent before the person leaves, so its answer is the one that arrives later.
    await waitFor(() => expect(deletesOf(fetchMock)).toHaveLength(1));
    view.unmount();
    await act(async () => answer(noContent()));
    await pause(20);
    expect(router.replace).not.toHaveBeenCalled();
    expect(screen.queryByText(`“${NAME}” was deleted.`)).toBeNull();
    expect(rowIdsOf(client, kind)).not.toContain(kind.id);
    expect(client.getQueryData(kind.queryKey)).toBeUndefined();
  });
});

describe.each(KINDS)("what stays in the browser, for $label", (kind) => {
  it("the name is in no storage, no document title and no console line", async () => {
    const log = vi.spyOn(console, "log").mockImplementation(() => {});
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    window.history.replaceState({}, "", kind.itemUrl);
    const { fetchMock } = openPage(kind, {
      [kind.del]: [() => problem(409, kind.changed), noContent],
    });
    await askToDelete(kind);
    confirm(kind);
    await screen.findByRole("heading", { name: en[kind.texts].changed.heading });
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(router.replace).toHaveBeenCalled());
    expect(writesOf(fetchMock)).not.toHaveLength(0);

    const logged = JSON.stringify([log.mock.calls, error.mock.calls, warn.mock.calls]);
    const stored = JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage });
    expect(logged).not.toContain(NAME);
    expect(stored).not.toContain(NAME);
    expect(document.title).not.toContain(NAME);
  });
});

const saveOf = (kind: Kind) => (kind === PROFILE ? en.ProfileForm.bar : en.ResumeForm.bar);
const buttonNamed = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;
const leaveQuestion = () =>
  screen.queryByRole("alertdialog") ?? screen.queryByText(en.DiscardDialog.leaveTitle);

describe.each(KINDS)("unsaved changes while it runs, for $label", (kind) => {
  it("Save, Discard and the delete button are disabled while it runs, and work again after a refusal", async () => {
    const answer = deferred();
    openPage(kind, { [kind.del]: answer.response });
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(isDisabled(buttonNamed(saveOf(kind).save))).toBe(true));
    expect(isDisabled(buttonNamed(saveOf(kind).discard))).toBe(true);
    expect(isDisabled(buttonNamed(en[kind.texts].button))).toBe(true);

    answer.answer(problem(500, "INTERNAL"));
    await screen.findByRole("heading", { name: en.Delete.unknownHeading });
    expect(isDisabled(buttonNamed(saveOf(kind).save))).toBe(false);
    expect(isDisabled(buttonNamed(saveOf(kind).discard))).toBe(false);
    expect(isDisabled(buttonNamed(en[kind.texts].button))).toBe(false);
  });

  it("a link pressed while it runs opens no question", async () => {
    openPage(kind, { [kind.del]: deferred().response });
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    await askToDelete(kind);
    confirm(kind);
    await pause(30);
    const link = document.createElement("a");
    link.href = kind === PROFILE ? "/cvs" : "/profiles";
    document.body.append(link);
    fireEvent.click(link);
    link.remove();
    expect(leaveQuestion()).toBeNull();
  });

  it.each([
    ["a link", (link: HTMLAnchorElement) => fireEvent.click(link)],
    ["Back", () => window.dispatchEvent(new PopStateEvent("popstate"))],
  ])(
    "after %s while it runs, a success moves nobody, shows no message and drops the copy and the row",
    async (_way, leave) => {
      window.history.replaceState({}, "", kind.itemUrl);
      const answer = deferred();
      const { client, fetchMock } = openPage(kind, { [kind.del]: answer.response });
      client.setQueryData(
        kind.listKey,
        kind === PROFILE
          ? [summaryOf(profileOf()), summaryOf(profileOf({ id: "other-1" }))]
          : [
              { id: kind.id, name: NAME },
              { id: "other-1", name: "Other" },
            ],
      );
      await askToDelete(kind);
      confirm(kind);
      await waitFor(() => expect(deletesOf(fetchMock)).toHaveLength(1));
      const link = document.createElement("a");
      link.href = kind === PROFILE ? "/cvs" : "/profiles";
      document.body.append(link);
      leave(link);
      link.remove();
      answer.answer(noContent());
      await pause(20);
      expect(router.replace).not.toHaveBeenCalled();
      expect(rowIdsOf(client, kind)).not.toContain(kind.id);
      expect(client.getQueryData(kind.queryKey)).toBeUndefined();
      cleanup();
      render(withClient(client, kind.emptyPage));
      expect(screen.queryByText(`“${NAME}” was deleted.`)).toBeNull();
    },
  );

  it("a modified click while it runs is not leaving: the success moves the person as usual", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const answer = deferred();
    const { client } = openPage(kind, { [kind.del]: answer.response });
    await askToDelete(kind);
    confirm(kind);
    await pause(10);
    const link = document.createElement("a");
    link.href = kind === PROFILE ? "/cvs" : "/profiles";
    document.body.append(link);
    fireEvent.click(link, { ctrlKey: true });
    link.remove();
    answer.answer(noContent());
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith(kind.destination));
    expect(client.getQueryData(kind.queryKey)).toBeUndefined();
  });

  it("a list that was already on its way does not bring the deleted row back", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const stale = deferred();
    const rows = kind === PROFILE ? [summaryOf(profileOf())] : [{ id: kind.id, name: NAME }];
    const listPath = kind === PROFILE ? "/search-profiles" : "/resumes";
    const { client, fetchMock } = openPage(kind, {
      [kind.list]:
        kind === PROFILE
          ? [() => json(200, rows), stale.response, () => json(200, [])]
          : [stale.response, () => json(200, [])],
      [kind.del]: noContent,
    });
    await screen.findByRole("button", { name: en[kind.texts].button });
    client.setQueryData(kind.listKey, rows);
    const listed = () => requestsOf(fetchMock).filter(({ path }) => path === listPath).length;
    const before = listed();
    if (kind === PROFILE) {
      const options = listSearchProfilesSearchProfilesGetOptions({ client: apiClient });
      void client.fetchQuery({ ...options, staleTime: 0 });
    } else {
      const options = listResumesResumesGetOptions({ client: apiClient });
      void client.fetchQuery({ ...options, staleTime: 0 });
    }
    // The stale request must really be on its way when the deletion ends.
    await waitFor(() => expect(listed()).toBeGreaterThan(before));
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(router.replace).toHaveBeenCalled());
    stale.answer(json(200, rows));
    await pause(20);
    expect(rowIdsOf(client, kind)).not.toContain(kind.id);
  });
});

describe("a typed box that is not added", () => {
  it("keeps the text typed in the Companies box after a refusal", async () => {
    openPage(PROFILE, { [PROFILE.del]: () => problem(409, PROFILE.changed) });
    fireEvent.change(await screen.findByLabelText("Companies"), {
      target: { value: "Example Corp" },
    });
    await askToDelete(PROFILE);
    confirm(PROFILE);
    await screen.findByRole("heading", { name: en.ProfileDelete.changed.heading });
    expect((screen.getByLabelText("Companies") as HTMLInputElement).value).toBe("Example Corp");
  });
});

describe.each(KINDS)("a check that ends during or after a refusal, for $label", (kind) => {
  it("does not replace the notice of the deletion", async () => {
    let version = 1;
    const answer = deferred();
    const { client } = openPage(kind, {
      [kind.read]: () => json(200, { ...kind.item(), version }),
      [kind.del]: answer.response,
    });
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    await askToDelete(kind);
    confirm(kind);
    version = 2;
    await act(() => client.refetchQueries({ queryKey: kind.queryKey }));
    answer.answer(problem(500, "INTERNAL"));
    await screen.findByRole("heading", { name: en.Delete.unknownHeading });
    version = 3;
    await act(() => client.refetchQueries({ queryKey: kind.queryKey }));
    await pause(10);
    expect(screen.getByRole("heading", { name: en.Delete.unknownHeading })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: en[kind.texts].changed.heading })).toBeNull();
  });
});

describe.each(KINDS)("a double press, for $label", (kind) => {
  it("sends one request when the confirm button is pressed again before the answer", async () => {
    const { fetchMock } = openPage(kind, { [kind.del]: () => new Promise<Response>(() => {}) });
    const dialog = await askToDelete(kind);
    const confirmButton = within(dialog).getByRole("button", { name: en[kind.texts].button });
    fireEvent.click(confirmButton);
    fireEvent.click(confirmButton);
    fireEvent.click(confirmButton);
    await pause(10);
    expect(deletesOf(fetchMock)).toHaveLength(1);
  });
});

// Round 3: the real provider, and the cases the round-2 checks did not reach.

/** Hands the client of the real provider to the test. */
function Probe({ onClient }: { onClient: (client: QueryClient) => void }) {
  onClient(useQueryClient());
  return null;
}

/** A page under the real `QueryProvider`, as the app draws it. */
function openWithProvider(kind: Kind, table: Parameters<typeof routes>[0] = {}) {
  const fetchMock = routes({
    [kind.read]: () => json(200, kind.item()),
    "GET /resumes": () => json(200, [{ id: "resume-1", name: NAME }]),
    "GET /search-profiles": () => json(200, []),
    ...table,
  });
  let client: QueryClient | undefined;
  const view = render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <QueryProvider>
        <Probe
          onClient={(c) => {
            client = c;
          }}
        />
        {kind.ui()}
      </QueryProvider>
    </NextIntlClientProvider>,
  );
  return { fetchMock, view, client: () => client as QueryClient };
}

describe.each(KINDS)("the real provider and a deletion, for $label", (kind) => {
  it("nothing of an item that was saved and then deleted stays in memory after leaving", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const { view, client } = openWithProvider(kind, {
      [`${kind.read.replace("GET", "POST")}/revise`]: () =>
        json(200, { ...kind.item(), name: TYPED, version: kind.item().version + 1 }),
      [kind.del]: noContent,
    });
    const inMemory = () =>
      JSON.stringify(
        client()
          .getMutationCache()
          .getAll()
          .map(({ state }) => state),
      );
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    fireEvent.click(buttonNamed(saveOf(kind).save));
    // The save is in memory while its page is open.
    await waitFor(() => expect(inMemory()).toContain(TYPED));
    await waitFor(() => expect(isDisabled(buttonNamed(en[kind.texts].button))).toBe(false));
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(router.replace).toHaveBeenCalled());
    view.unmount();
    await pause(20);
    expect(inMemory()).not.toContain(TYPED);
  });

  it("a deletion still running when its page is left drops the copy and the row", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const answer = deferred();
    const { view, client, fetchMock } = openWithProvider(kind, { [kind.del]: answer.response });
    client().setQueryData(
      kind.listKey,
      kind === PROFILE ? [summaryOf(profileOf())] : [{ id: kind.id, name: NAME }],
    );
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(deletesOf(fetchMock)).toHaveLength(1));
    view.unmount();
    answer.answer(noContent());
    await pause(20);
    expect(client().getQueryData(kind.queryKey)).toBeUndefined();
    expect(rowIdsOf(client(), kind)).not.toContain(kind.id);
  });
});

describe.each(KINDS)("what the person sees in the round 3 cases, for $label", (kind) => {
  it("Discard after a refusal for an old version loads the saved version", async () => {
    openPage(kind, {
      [kind.read]: [
        () => json(200, kind.item()),
        () => json(200, { ...kind.item(), name: "Saved elsewhere" }),
      ],
      [kind.del]: () => problem(409, kind.changed),
    });
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    await askToDelete(kind);
    confirm(kind);
    await screen.findByRole("heading", { name: en[kind.texts].changed.heading });
    fireEvent.click(buttonNamed(saveOf(kind).discard));
    const dialog = screen.queryByRole("alertdialog", { name: /discard/i });
    if (dialog)
      fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));
    await waitFor(() => expect(field(kind).value).toBe("Saved elsewhere"));
  });

  it("when that load fails, the notice of a failed load shows", async () => {
    openPage(kind, {
      [kind.read]: [() => json(200, kind.item()), () => problem(500, "INTERNAL")],
      [kind.del]: () => problem(409, kind.changed),
    });
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    await askToDelete(kind);
    confirm(kind);
    await screen.findByRole("heading", { name: en[kind.texts].changed.heading });
    fireEvent.click(buttonNamed(saveOf(kind).discard));
    const dialog = screen.queryByRole("alertdialog", { name: /discard/i });
    if (dialog)
      fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));
    expect(await screen.findByText(/could not be loaded/)).toBeTruthy();
  });

  it("a page of the item opened again while it is being deleted is locked, then says it does not exist", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const answer = deferred();
    const { client, fetchMock } = openPage(kind, { [kind.del]: answer.response });
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(deletesOf(fetchMock)).toHaveLength(1));
    const again = document.createElement("div");
    document.body.append(again);
    const second = render(withClient(client, kind.ui()), { container: again });
    const deleteAgain = within(again).getByRole("button", { name: en[kind.texts].button });
    await waitFor(() => expect(isDisabled(deleteAgain)).toBe(true));
    answer.answer(noContent());
    expect(
      await within(again).findByRole("heading", {
        name: kind === PROFILE ? en.ProfilesPage.notFoundTitle : en.ResumePage.notFoundTitle,
      }),
    ).toBeTruthy();
    second.unmount();
    again.remove();
  });

  it("a check that brings a newer version while it runs does not change the form", async () => {
    let version = 1;
    const answer = deferred();
    const { client } = openPage(kind, {
      [kind.read]: () =>
        json(200, { ...kind.item(), version, name: version === 1 ? NAME : "Saved elsewhere" }),
      [kind.del]: answer.response,
    });
    fireEvent.change(await screen.findByLabelText(kind.nameLabel), { target: { value: TYPED } });
    await askToDelete(kind);
    confirm(kind);
    version = 2;
    await act(() => client.refetchQueries({ queryKey: kind.queryKey }));
    await pause(10);
    expect(field(kind).value).toBe(TYPED);
    expect(screen.queryByRole("heading", { name: en[kind.texts].changed.heading })).toBeNull();
    answer.answer(noContent());
  });

  it("a 404 drops the copy and the row of the list", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const { client } = openPage(kind, { [kind.del]: () => problem(404, kind.notFound) });
    client.setQueryData(
      kind.listKey,
      kind === PROFILE
        ? [summaryOf(profileOf()), summaryOf(profileOf({ id: "other-1" }))]
        : [
            { id: kind.id, name: NAME },
            { id: "other-1", name: "Other" },
          ],
    );
    await askToDelete(kind);
    confirm(kind);
    await screen.findByRole("heading", { name: en[kind.texts].gone.heading });
    expect(client.getQueryData(kind.queryKey)).toBeUndefined();
    expect(rowIdsOf(client, kind)).not.toContain(kind.id);
  });

  it("the message after deleting is inside a status region", async () => {
    window.history.replaceState({}, "", kind.itemUrl);
    const { client } = openPage(kind, { [kind.del]: noContent });
    await askToDelete(kind);
    confirm(kind);
    await waitFor(() => expect(router.replace).toHaveBeenCalled());
    cleanup();
    render(withClient(client, kind.emptyPage));
    const message = await screen.findByText(`“${NAME}” was deleted.`);
    expect(message.closest('[role="status"]')).not.toBeNull();
  });
});

describe("the new profile has no delete button", () => {
  it("a profile that is not saved yet shows no delete button", async () => {
    routes({
      "GET /resumes": () => json(200, [{ id: "resume-1", name: NAME }]),
      "GET /search-profiles": () => json(200, []),
    });
    render(withClient(newClient(), <NewProfileSection />));
    await screen.findByLabelText("Profile name");
    expect(screen.queryByRole("button", { name: en.ProfileDelete.button })).toBeNull();
  });
});
