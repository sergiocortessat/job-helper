"use client";

import { useCallback, useState } from "react";

/** The parts of a form that are open on the phone. They all start closed. */
export function useOpenParts() {
  const [openParts, setOpenParts] = useState<ReadonlySet<string>>(new Set<string>());
  const setPartOpen = useCallback((part: string, open: boolean) => {
    setOpenParts((parts) => {
      const next = new Set(parts);
      if (open) next.add(part);
      else next.delete(part);
      return next;
    });
  }, []);

  return { openParts, setPartOpen };
}
