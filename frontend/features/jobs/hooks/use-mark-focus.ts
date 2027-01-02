"use client";

import { useEffect, useState } from "react";

/** Where the focus goes once it is on the page: after a mark, or after an offer is opened. */
export type FocusTarget =
  | { kind: "title" }
  | { kind: "row"; id: string }
  | { kind: "undo" }
  | { kind: "notice" }
  | { kind: "page" };

const SELECTORS = {
  title: "article [data-offer-title]",
  undo: "[data-undo]",
  notice: "[data-notice-area] [tabindex]",
  page: "header h1",
};

/** The list is not on screen while the phone shows an offer, so its targets wait for it. */
export function useMarkFocus(offerOnPhone: boolean, viewKey: string) {
  const [target, setTarget] = useState<FocusTarget | null>(null);

  // A target that never came must not take the focus later, in another list.
  // biome-ignore lint/correctness/useExhaustiveDependencies: it runs when the view changes
  useEffect(() => setTarget(null), [viewKey]);

  useEffect(() => {
    if (!target || (offerOnPhone && target.kind !== "title" && target.kind !== "notice")) return;
    const selector = target.kind === "row" ? `[data-row="${target.id}"] a` : SELECTORS[target.kind];
    const element = document.querySelector<HTMLElement>(selector);
    if (!element) return;
    // The title of an offer and "Undo" are where the person already looks.
    element.focus({ preventScroll: target.kind === "title" || target.kind === "undo" });
    setTarget(null);
  });

  return setTarget;
}
