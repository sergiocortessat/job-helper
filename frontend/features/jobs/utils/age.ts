const DAY_MS = 24 * 60 * 60 * 1000;

/** A date such as "2027-01-02" is that day here, and not midnight in UTC. */
function localDay(value: string): Date {
  const [year, month, day] = value.split("-").map(Number);
  const date = value.length === 10 ? new Date(year, month - 1, day) : new Date(value);
  date.setHours(0, 0, 0, 0);
  return date;
}

/** How many days of the calendar of the browser have passed since a date or a time. */
export function daysAgo(value: string, now: Date): number {
  const today = new Date(now);
  today.setHours(0, 0, 0, 0);
  // Rounded, because a day with a change of the clock is not 24 hours long.
  return Math.max(0, Math.round((today.getTime() - localDay(value).getTime()) / DAY_MS));
}
