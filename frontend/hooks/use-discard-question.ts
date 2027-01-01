"use client";

import { type RefObject, useRef, useState } from "react";

/**
 * The question of the "Discard" button. `outdated` is true when discarding has to load the saved
 * version first.
 */
export function useDiscardQuestion(titleRef: RefObject<HTMLElement | null>, outdated: boolean) {
  const [asking, setAsking] = useState(false);
  const discarded = useRef(false);
  const discardRef = useRef<HTMLButtonElement>(null);

  return {
    asking,
    /** For the "Discard" button. */
    discardRef,
    ask: () => {
      discarded.current = false;
      setAsking(true);
    },
    keep: () => setAsking(false),
    confirm: () => {
      discarded.current = true;
      setAsking(false);
    },
    // After discarding, the "Discard" button is gone. While the saved version loads it is still
    // there, and the focus then goes to the title or to the notice.
    focusOnClose: () => (discarded.current && !outdated ? titleRef.current : discardRef.current),
  };
}
