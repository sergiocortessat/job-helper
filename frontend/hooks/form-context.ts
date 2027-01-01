"use client";

import { createContext, useContext } from "react";

type SaveFormContextValue = {
  /** While saving, the fields cannot be changed. */
  saving: boolean;
  /** The parts that are open on the phone. */
  openParts: ReadonlySet<string>;
  setPartOpen: (part: string, open: boolean) => void;
};

/** What the parts of a form share. */
export const SaveFormContext = createContext<SaveFormContextValue>({
  saving: false,
  openParts: new Set(),
  setPartOpen: () => {},
});

export function useSaveFormContext() {
  return useContext(SaveFormContext);
}
