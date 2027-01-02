import type { ProfileOffersResponse } from "@/lib/api/generated/types.gen";
import type { Row, Status } from "../types/offers";

/** A row of the list and where it was. */
export type PlacedRow = { row: Row; index: number };

/** A change of status of one offer, or of the ads of a group. */
export type Mark = {
  ids: string[];
  status: Status;
  profileId: string;
  /** With the request for several offers, which only dismisses new ones and undoes that. */
  several: boolean;
  /** The title that the messages name. */
  title: string;
  /** When it was asked. */
  at: string;
  /** For an undo: the rows as they were, and the mark that it takes back. */
  restore?: PlacedRow[];
  undoOf?: Mark;
  /** Set when the API answers. */
  changed?: string[];
  failed?: boolean;
};

const idsOf = (row: Row) => (row.group ? row.group.ads.map((ad) => ad.id) : [row.id]);

/** How many rows are in each status. A group counts once. */
function countsOf(rows: Row[]): ProfileOffersResponse["counts"] {
  const counts = {
    new: 0,
    saved: 0,
    applied: 0,
    interview: 0,
    offer: 0,
    rejected: 0,
    dismissed: 0,
  };
  for (const row of rows) counts[row.status] += 1;
  return counts;
}

type Ad = NonNullable<Row["group"]>["ads"][number];

function rowOfAd({ place: _place, links: _links, ...ad }: Ad): Row {
  return { ...ad, group: null };
}

/** The rows that a row becomes: a marked ad leaves its group and is a row of its own. */
function markedRow(row: Row, ids: Set<string>, status: Status, at: string): Row[] {
  const marked = <Offer extends { status: Status }>(offer: Offer) =>
    offer.status === status ? offer : { ...offer, status, status_changed_at: at };
  const { group } = row;
  if (!group) return [ids.has(row.id) ? marked(row) : row];

  const leaving = group.ads.filter((ad) => ids.has(ad.id));
  if (leaving.length === 0) return [row];
  const staying = group.ads.filter((ad) => !ids.has(ad.id));
  const rows = leaving.map((ad) => marked(rowOfAd(ad)));
  if (staying.length === 0) return rows;
  if (staying.length === 1) return [rowOfAd(staying[0]), ...rows];
  const rest = {
    ...group,
    ads: staying,
    place: staying[0].place,
    place_has_city: staying[0].place.includes(","),
    ad_count: staying.length,
    more_ads: staying.length - 1,
  };
  return [{ ...rowOfAd(staying[0]), group: rest }, ...rows];
}

/** The list as it is once the mark is saved, as far as the web app can tell before that. */
export function applyMark(data: ProfileOffersResponse, mark: Mark): ProfileOffersResponse {
  let offers: Row[];
  if (mark.restore) {
    const ids = new Set(mark.restore.flatMap(({ row }) => idsOf(row)));
    offers = data.offers.filter((row) => !idsOf(row).some((id) => ids.has(id)));
    for (const { row, index } of mark.restore) offers.splice(index, 0, row);
  } else {
    const ids = new Set(mark.ids);
    offers = data.offers.flatMap((row) => markedRow(row, ids, mark.status, mark.at));
  }
  return { ...data, offers, counts: countsOf(offers) };
}

/** In pieces that the API takes in one request. */
export function chunks<Item>(items: Item[], size: number): Item[][] {
  const pieces: Item[][] = [];
  for (let start = 0; start < items.length; start += size) {
    pieces.push(items.slice(start, start + size));
  }
  return pieces;
}
