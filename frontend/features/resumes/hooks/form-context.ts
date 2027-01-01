"use client";

import { createContext, useContext } from "react";

/** The parts of the form, which fold on the phone. */
export type PartName = "name" | "contact" | "textSections" | "skills" | "roles" | "projects";

/** The part that holds a field, such as `contact` for `fullName`. */
export function partOf(path: string): PartName {
  const first = path.split(".")[0];
  return first === "fullName" ? "contact" : (first as PartName);
}

type FormContextValue = {
  /** While saving, the fields cannot be changed. */
  saving: boolean;
  /** The parts that are open on the phone. */
  openParts: ReadonlySet<PartName>;
  setPartOpen: (part: PartName, open: boolean) => void;
};

export const FormContext = createContext<FormContextValue>({
  saving: false,
  openParts: new Set(),
  setPartOpen: () => {},
});

export function useResumeFormContext() {
  return useContext(FormContext);
}
