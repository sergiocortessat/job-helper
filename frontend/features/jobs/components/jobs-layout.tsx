"use client";

import { ArrowLeft } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/lib/i18n/navigation";
import type { Tab } from "../constants/views";

type Props = {
  list: ReactNode;
  /** What is said about a mark, above the offer. */
  offerNotice: ReactNode;
  /** The open offer, if there is one to show. */
  offer: ReactNode;
  /** On the phone, whether the offer is on screen in place of the list. */
  offerOnPhone: boolean;
  /** Without rows and filters, the list takes the whole width. */
  wide: boolean;
  tab: Tab;
  backHref: string;
  onBack: () => void;
};

/**
 * On desktop, the list beside the open offer, each with its own scroll. On the phone, one of
 * them. Both stay in place when the width changes, and the list is never taken off the page.
 */
export function JobsLayout(props: Props) {
  const { list, offer, offerNotice, offerOnPhone, wide, tab, backHref, onBack } = props;
  const t = useTranslations("JobsPage");

  return (
    <div
      className={
        wide && !offer ? undefined : "lg:grid lg:grid-cols-[minmax(18rem,1fr)_2fr] lg:gap-8"
      }
    >
      {/* It stays under the bar of tabs, and scrolls on its own. The page scrolls the offer. */}
      <div
        className={`min-w-0 lg:sticky lg:top-(--tabs-bar-height) lg:-m-1.5 lg:h-[calc(100dvh-var(--tabs-bar-height)-1.5rem)] lg:self-start lg:overflow-y-auto lg:p-1.5 lg:scroll-pt-(--notice-height,0px) ${
          offerOnPhone ? "max-lg:hidden" : ""
        }`}
      >
        {list}
      </div>
      {offer && (
        <div className={`min-w-0 ${offerOnPhone ? "" : "max-lg:hidden"}`}>
          <Link
            href={backHref}
            prefetch={false}
            scroll={false}
            onNavigate={(navigation) => {
              navigation.preventDefault();
              onBack();
            }}
            className={buttonVariants({ variant: "quiet", className: "mb-2 lg:hidden" })}
          >
            <ArrowLeft aria-hidden="true" className="size-5" />
            {t(`back.${tab}`)}
          </Link>
          {offerNotice}
          {offer}
        </div>
      )}
    </div>
  );
}
