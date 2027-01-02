import type { Row } from "../types/offers";

/** Whether the row is the offer, or a group that has it. */
export function holdsOffer(row: Row, offerId: string): boolean {
  return row.id === offerId || Boolean(row.group?.ads.some((ad) => ad.id === offerId));
}

/**
 * The notices of one offer of the list. In a group, the notices that only the group has are
 * those of the first ad too.
 */
export function noticesOf(row: Row, offerId: string): string[] {
  const { group } = row;
  if (!group) return row.notices;
  const ad = group.ads.find(({ id }) => id === offerId);
  if (!ad) return [];
  const ofGroupOnly = group.notices.filter((code) => !group.ads[0].notices.includes(code));
  return [...new Set([...ad.notices, ...ofGroupOnly])];
}
