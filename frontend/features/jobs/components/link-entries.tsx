"use client";

import { useTranslations } from "next-intl";
import { Fragment, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { TextLink } from "@/components/ui/text-link";
import { useIsDesktop } from "@/hooks/use-is-desktop";
import { cn } from "@/lib/utils";
import { isWebLink } from "../utils/safe-link";

export type Entry = {
  key: string;
  /** Places of a link, or the city of an ad. `null` for a link without places. */
  name: string | null;
  links: { source: string; page_url: string }[];
  /** With it, the name shows that ad on the page. */
  pick?: { href: string; onPick: () => void };
};

type Props = {
  heading: string;
  level: "h2" | "h3";
  /** In the order of the API. */
  entries: Entry[];
  /** The entry that is on the page. */
  currentKey: string;
  /** How many entries desktop starts with. All of them without it. */
  desktopLimit?: number;
};

/**
 * "Links", or the cities of a group. The phone starts with the entry that is on the page, and
 * "Show {n} more" shows the others.
 */
export function LinkEntries(props: Props) {
  const { heading, level: Heading, entries, currentKey, desktopLimit } = props;
  const t = useTranslations("JobsPage");
  const isDesktop = useIsDesktop();
  const [expanded, setExpanded] = useState(false);
  /** The entry that gets the focus after the button showed it. */
  const [focusKey, setFocusKey] = useState<string | null>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const picked = useRef(false);

  const current = entries.findIndex((entry) => entry.key === currentKey);
  const limit = desktopLimit ?? entries.length;
  let first: Entry[];
  if (!isDesktop) first = entries.filter((entry) => entry.key === currentKey);
  // All of them when the one on the page would not be among the first.
  else first = current < limit ? entries.slice(0, limit) : entries;
  const shown = expanded ? entries : first;
  const hidden = entries.length - shown.length;

  useEffect(() => {
    if (focusKey === null) return;
    listRef.current?.querySelector<HTMLElement>(`[data-entry="${focusKey}"] a`)?.focus();
    setFocusKey(null);
  }, [focusKey]);

  // The name that was pressed stops being a link, so the focus stays on it as a text.
  useEffect(() => {
    if (!picked.current) return;
    picked.current = false;
    listRef.current?.querySelector<HTMLElement>(`[data-entry="${currentKey}"] [tabindex]`)?.focus();
  }, [currentKey]);

  return (
    <section className="flex flex-col gap-3">
      <Heading className="font-semibold text-offer-heading">{heading}</Heading>
      <ul ref={listRef} className="flex flex-col divide-y">
        {shown.map((entry) => {
          const isCurrent = entry.key === currentKey;
          return (
            <li
              key={entry.key}
              data-entry={entry.key}
              className="flex flex-col items-start py-2 text-sm first:pt-0"
            >
              {entry.name && (
                <EntryName
                  entry={entry}
                  current={isCurrent}
                  onPicked={() => {
                    picked.current = true;
                  }}
                />
              )}
              {/* One line of text, which can wrap anywhere between its words. */}
              <p>
                {entry.links.map((link) => (
                  <Fragment key={`${link.source} ${link.page_url}`}>
                    <SourceLink link={link} />{" "}
                  </Fragment>
                ))}
                {isCurrent && <span className="text-muted-foreground">· {t("textOnPage")}</span>}
              </p>
            </li>
          );
        })}
      </ul>
      {hidden > 0 && (
        <Button
          variant="secondary"
          className="w-full"
          onClick={() => {
            setFocusKey(entries.find((entry) => !first.includes(entry))?.key ?? null);
            setExpanded(true);
          }}
        >
          {t("showHidden", { count: hidden })}
        </Button>
      )}
    </section>
  );
}

type EntryNameProps = { entry: Entry; current: boolean; onPicked: () => void };

function EntryName({ entry, current, onPicked }: EntryNameProps) {
  const { pick } = entry;
  if (current || !pick) {
    return (
      <span tabIndex={-1} className={cn("text-base", current && "font-semibold")}>
        {entry.name}
      </span>
    );
  }
  return (
    <TextLink
      href={pick.href}
      onNavigate={(navigation) => {
        navigation.preventDefault();
        onPicked();
        pick.onPick();
      }}
    >
      {entry.name}
    </TextLink>
  );
}

/** The name of a source, as a link to the offer there. */
function SourceLink({ link }: { link: Entry["links"][number] }) {
  const t = useTranslations("JobsPage");
  const key = `sources.${link.source as "jobicy"}` as const;
  const name = t.has(key) ? t(key) : link.source;
  if (!isWebLink(link.page_url)) return <span>{name}</span>;
  return (
    <TextLink external href={link.page_url}>
      {name}
    </TextLink>
  );
}
