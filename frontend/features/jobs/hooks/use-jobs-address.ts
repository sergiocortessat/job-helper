"use client";

import { useSearchParams } from "next/navigation";
import { type JobsView, parseView, viewHref } from "../utils/address";

/** The view that the address says, and the ways to change it. */
export function useJobsAddress() {
  const view = parseView(useSearchParams());

  function hrefTo(changes: Partial<JobsView>) {
    return viewHref({ ...view, ...changes });
  }

  /**
   * Changes the address without asking the web server for a page. An offer that is pushed is
   * marked in the history, so that "back" can go back to the list.
   */
  function go(changes: Partial<JobsView>, mode: "push" | "replace") {
    // The path is kept as it is, with the locale if it has one.
    const query = hrefTo(changes).replace("/jobs", "");
    const url = `${window.location.pathname}${query}`;
    // A new object each time: Next.js ignores a change with the state it wrote itself.
    if (mode === "push") {
      window.history.pushState({ openedFromList: Boolean(changes.offer) }, "", url);
    } else {
      const openedFromList = Boolean(window.history.state?.openedFromList);
      window.history.replaceState({ openedFromList }, "", url);
    }
  }

  /** From an offer to the list, on the phone. */
  function closeOffer() {
    if (window.history.state?.openedFromList) window.history.back();
    else go({ offer: null }, "replace");
  }

  return { view, hrefTo, go, closeOffer };
}
