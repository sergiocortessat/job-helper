import { COUNTRIES } from "@/lib/countries";
import { STATUSES, TABS, type Tab } from "../constants/views";
import type { Status } from "../types/offers";

/** What the address of Jobs says to show: only codes and ids. */
export type JobsView = {
  profile: string | null;
  tab: Tab;
  /** Only in "all". */
  status: Status | null;
  country: string | null;
  offer: string | null;
};

function known<Code extends string>(value: string | null, codes: readonly Code[]): Code | null {
  return codes.find((code) => code === value) ?? null;
}

/** An unknown tab, status or country is ignored. */
export function parseView(params: URLSearchParams): JobsView {
  const tab = known(params.get("tab"), TABS) ?? "new";
  return {
    profile: params.get("profile") || null,
    tab,
    status: tab === "all" ? known(params.get("status"), STATUSES) : null,
    country: known(params.get("country"), COUNTRIES),
    offer: params.get("offer") || null,
  };
}

/** The address of a view, without the locale. */
export function viewHref(view: JobsView): string {
  const params = new URLSearchParams();
  if (view.profile) params.set("profile", view.profile);
  if (view.tab !== "new") params.set("tab", view.tab);
  if (view.status) params.set("status", view.status);
  if (view.country) params.set("country", view.country);
  if (view.offer) params.set("offer", view.offer);
  const query = params.toString();
  return query ? `/jobs?${query}` : "/jobs";
}
