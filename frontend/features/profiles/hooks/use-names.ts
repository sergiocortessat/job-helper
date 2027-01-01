"use client";

import { useLocale } from "next-intl";
import { useMemo } from "react";

/**
 * The names of countries or languages in the language of the page, in its alphabetical order.
 * The server and the browser may know different names, so they are only drawn after the API
 * answers, which happens in the browser.
 */
export function useNames(type: "region" | "language", codes: readonly string[]) {
  const locale = useLocale();

  return useMemo(() => {
    const names = new Intl.DisplayNames(locale, { type });
    const collator = new Intl.Collator(locale);
    const nameOf = (code: string) => names.of(code) ?? code;
    const options = codes
      .map((code) => ({ value: code, label: nameOf(code) }))
      .sort((a, b) => collator.compare(a.label, b.label));
    return { nameOf, options };
  }, [locale, type, codes]);
}
