"use client";

import { useEffect, useRef } from "react";

/**
 * The "Try again" button goes away when its retry works, so the focus moves to the page title.
 * Give `titleRef` to the title and call `tryAgain` from the button.
 */
export function useRetryFocus(kind: string, retry: () => void) {
  const titleRef = useRef<HTMLHeadingElement>(null);
  const retriedByButton = useRef(false);

  useEffect(() => {
    if (retriedByButton.current && (kind === "ready" || kind === "empty")) {
      titleRef.current?.focus();
    }
    if (kind !== "retrying") {
      retriedByButton.current = false;
    }
  }, [kind]);

  function tryAgain() {
    retriedByButton.current = true;
    retry();
  }

  return { titleRef, tryAgain };
}
