/** What parts typed text into values. A company's name may hold a comma, so there it does not. */
export function splitValues(text: string, commaSeparates: boolean): string[] {
  return text.split(commaSeparates ? /[,\r\n]+/ : /[\r\n]+/);
}

/**
 * Adds typed texts to a list of values. Blank texts add nothing, and one already there is not
 * added again: case and outer spaces do not count.
 */
export function addValues(values: string[], texts: string[]) {
  const key = (value: string) => value.trim().toLowerCase();
  const taken = new Set(values.map(key));
  const added: string[] = [];
  const repeated: string[] = [];
  for (const text of texts) {
    const value = text.trim();
    if (!value) continue;
    if (taken.has(key(value))) {
      repeated.push(value);
    } else {
      taken.add(key(value));
      added.push(value);
    }
  }
  return { values: [...values, ...added], added, repeated };
}
