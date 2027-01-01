// @vitest-environment jsdom
// Text typed in a box and not added, when a newer version of the profile arrives by the check.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import en from "../../locales/en.json" with { type: "json" };
import { deferred, json, routes } from "./helpers/fetch-steps";
import { profileOf, summaryOf } from "./helpers/profile-fixtures";
import { cleanup, stubBrowser } from "./helpers/render";
import { SAMPLE_RESUME } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

const ONE = "GET /search-profiles/profile-1";
const SAVED_COMPANY = "Example Corp, Ltd";
const NEWER_COMPANY = "Newer company";

function Providers({ client, children }: { client: QueryClient; children: ReactNode }) {
  return (
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </NextIntlClientProvider>
  );
}

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

/** The profile, then the same profile again: the second visit checks it with the API. */
async function reopen(client: QueryClient) {
  const first = render(<ProfileSection id="profile-1" />, {
    wrapper: ({ children }) => <Providers client={client}>{children}</Providers>,
  });
  await screen.findByLabelText("Profile name");
  first.unmount();
  render(<ProfileSection id="profile-1" />, {
    wrapper: ({ children }) => <Providers client={client}>{children}</Providers>,
  });
  await screen.findByLabelText("Profile name");
}

function serve(check: ReturnType<typeof deferred>) {
  return routes({
    [ONE]: [() => json(200, profileOf()), check.response],
    "GET /search-profiles": () => json(200, [summaryOf(profileOf())]),
    "GET /resumes": () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
  });
}

const companies = () => screen.getByLabelText("Companies") as HTMLInputElement;
const languages = () =>
  screen.getByRole("combobox", { name: "Languages you accept" }) as HTMLInputElement;
const chips = () =>
  screen
    .queryAllByRole("button", { name: /^Remove /, hidden: true })
    .map((button) => button.getAttribute("aria-label"));

describe("text typed in a box and not added, when a newer version arrives", () => {
  it("keeps the typed text in both boxes, changes no value, and asks with a notice that takes no focus", async () => {
    const check = deferred();
    serve(check);
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false, gcTime: Infinity } },
    });
    await reopen(client);

    const chipsBefore = chips();
    expect(chipsBefore).toContain(`Remove ${SAVED_COMPANY}`);
    companies().focus();
    fireEvent.change(companies(), { target: { value: "Typed company" } });
    fireEvent.change(languages(), { target: { value: "Fren" } });
    check.answer(
      json(
        200,
        profileOf({
          version: 2,
          filters: { ...profileOf().filters, excluded_companies: [NEWER_COMPANY] },
        }),
      ),
    );

    await screen.findByRole("region", { name: en.ProfileNotice.changed.heading });
    expect(companies().value).toBe("Typed company");
    expect(languages().value).toBe("Fren");
    expect(chips()).toEqual(chipsBefore);
    expect(document.activeElement).toBe(companies());
  });
});
