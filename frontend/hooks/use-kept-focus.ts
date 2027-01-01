"use client";

import { useEffect, useState } from "react";

const FOCUSABLE = "main :is(a[href], button, input, textarea, [tabindex])";

type Place = { id: string; position: number };

/**
 * Filling a form again draws the items of its lists anew, and the focus in one of them is lost.
 * `keepFocus` runs the change and puts the focus back on the same field or button.
 */
export function useKeptFocus() {
  const [place, setPlace] = useState<Place | null>(null);

  // Runs once the change is on the page.
  useEffect(() => {
    if (!place || document.activeElement !== document.body) return;
    const target =
      document.getElementById(place.id) ??
      document.querySelectorAll<HTMLElement>(FOCUSABLE)[place.position];
    target?.focus({ preventScroll: true });
    // The cursor goes after the text, and not before it.
    if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement) {
      target.setSelectionRange(target.value.length, target.value.length);
    }
  }, [place]);

  return function keepFocus(change: () => void) {
    const focused = document.activeElement;
    const position = [...document.querySelectorAll(FOCUSABLE)].indexOf(focused as Element);
    change();
    if (focused && position >= 0) setPlace({ id: focused.id, position });
  };
}
