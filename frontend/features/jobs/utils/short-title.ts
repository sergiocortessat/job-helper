/** A message is short: a longer title is cut in it. The list and the offer keep it whole. */
const LENGTH = 60;

/** The title, or its first words that fit, ending in "…". */
export function shortTitle(title: string): string {
  if (title.length <= LENGTH) return title;
  // One more, so that a word that ends just at the limit is kept.
  const start = title.slice(0, LENGTH + 1);
  const end = start.lastIndexOf(" ");
  const words = start.slice(0, end > 0 ? end : LENGTH);
  // Without the comma or the dash that joined the next word.
  return `${words.replace(/[\s,.;:(–—|-]+$/, "")}…`;
}
