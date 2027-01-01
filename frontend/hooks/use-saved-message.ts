"use client";

import { useEffect, useState } from "react";

/**
 * Whether to say that the form is saved: from a save until the next change. `justSaved` is for a
 * page that was opened by saving.
 */
export function useSavedMessage(justSaved: boolean | undefined, isDirty: boolean) {
  const [shown, setShown] = useState(false);
  // Set after the first draw, so screen readers announce it.
  useEffect(() => {
    if (justSaved) setShown(true);
  }, [justSaved]);
  useEffect(() => {
    if (isDirty) setShown(false);
  }, [isDirty]);

  return {
    showSaved: shown && !isDirty,
    announceSaved: () => setShown(true),
    hideSaved: () => setShown(false),
  };
}
