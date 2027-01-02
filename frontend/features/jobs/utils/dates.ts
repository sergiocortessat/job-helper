/** "30 January 2027". A date without a time keeps its day in every time zone. */
export function fullDate(value: string, locale: string): string {
  const format = new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: value.length === 10 ? "UTC" : undefined,
  });
  // In British order: the day first.
  const parts = format.formatToParts(new Date(value));
  const part = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((found) => found.type === type)?.value;
  return `${part("day")} ${part("month")} ${part("year")}`;
}
