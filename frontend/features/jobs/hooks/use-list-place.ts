"use client";

import { useLayoutEffect, useRef, useState } from "react";

/**
 * Keeps the place of the list while the phone shows an offer in its stead. `leave` is called as
 * the offer opens. On the way back, the page returns to that place, with the focus on the row.
 */
export function useListPlace(offerId: string | null, viewKey: string, isDesktop: boolean) {
  /** How far each view of the list was scrolled. */
  const [places] = useState(() => new Map<string, number>());
  const openRow = useRef<string | null>(null);
  const wasOpen = useRef(false);

  useLayoutEffect(() => {
    const open = offerId !== null;
    if (open === wasOpen.current) return;
    wasOpen.current = open;
    if (isDesktop) return;
    if (open) {
      window.scrollTo(0, 0);
      return;
    }
    const place = places.get(viewKey);
    if (place !== undefined) window.scrollTo(0, place);
    // Without a saved place, the focus brings the row into view.
    document
      .querySelector<HTMLElement>(`[data-row="${openRow.current}"] a`)
      ?.focus({ preventScroll: place !== undefined });
  }, [offerId, viewKey, isDesktop, places]);

  return {
    leave(rowId: string) {
      openRow.current = rowId;
      places.set(viewKey, window.scrollY);
    },
    /** The row to go back to, also when the offer was not opened with a tap. */
    remember(rowId: string) {
      openRow.current = rowId;
    },
  };
}
