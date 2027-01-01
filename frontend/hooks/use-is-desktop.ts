"use client";

import { useSyncExternalStore } from "react";

// From 1024 px: the same width as the `lg:` prefix.
const DESKTOP = "(width >= 64rem)";

function subscribe(onChange: () => void) {
  const media = window.matchMedia(DESKTOP);
  media.addEventListener("change", onChange);
  return () => media.removeEventListener("change", onChange);
}

/**
 * The forms are only drawn in the browser, after a file is read or the API answers, so their first
 * draw already has the right width.
 */
export function useIsDesktop(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => window.matchMedia(DESKTOP).matches,
    () => false,
  );
}
