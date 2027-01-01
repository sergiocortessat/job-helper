/** A name as it is searched: accents, case and punctuation do not count. */
export function plainName(text: string, locale: string): string {
  return text
    .normalize("NFD")
    .replace(/[\p{M}\p{P}]/gu, "")
    .toLocaleLowerCase(locale)
    .trim();
}

/**
 * The options whose name holds the typed text: first those that start with it, then the rest,
 * each group in the alphabetical order of `locale`. With nothing typed, all as they are.
 */
export function matchNames<Option extends { label: string }>(
  options: readonly Option[],
  typed: string,
  locale: string,
): readonly Option[] {
  const query = plainName(typed, locale);
  if (!query) return options;

  const collator = new Intl.Collator(locale);
  const later = (option: Option) => (plainName(option.label, locale).startsWith(query) ? 0 : 1);
  return options
    .filter((option) => plainName(option.label, locale).includes(query))
    .sort((a, b) => later(a) - later(b) || collator.compare(a.label, b.label));
}
