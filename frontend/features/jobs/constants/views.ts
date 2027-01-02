import type { Status } from "../types/offers";

/** In the order of the header. Each one but "all" shows the status of its name. */
export const TABS = ["new", "saved", "applied", "interview", "all"] as const;
export type Tab = (typeof TABS)[number];

export const STATUSES: readonly Status[] = [
  "new",
  "saved",
  "applied",
  "interview",
  "offer",
  "rejected",
  "dismissed",
];

/**
 * The buttons of each status, with the status each one sets. The first one is the main one.
 * The API allows any change: these are only the usual next steps.
 */
export const QUICK_STATUSES: Record<Status, readonly Status[]> = {
  new: ["saved", "applied", "dismissed"],
  saved: ["applied", "dismissed"],
  applied: ["interview", "rejected"],
  interview: ["offer", "rejected"],
  offer: [],
  rejected: [],
  dismissed: ["new"],
};

/** How many offers the API marks in one request. */
export const MARK_LIMIT = 500;

/** The notices of the API that are about the place. A row shows at most one of them. */
export const PLACE_NOTICES = [
  "location_text_restricts",
  "location_check_hiring",
  "location_unknown",
] as const;

/** How many rows the list shows at first, and adds each time. */
export const PAGE_SIZE = 25;
