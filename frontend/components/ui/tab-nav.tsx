import { Link } from "@/lib/i18n/navigation";

type Tab = {
  href: string;
  label: string;
  current: boolean;
  /**
   * When a click is about to open the page in this tab of the browser. It can cancel that, to
   * change only the address.
   */
  onOpen?: (navigation: { preventDefault: () => void }) => void;
  /** `false` for a link to the page on screen with another query: there is nothing to load. */
  prefetch?: boolean;
};

type Props = {
  /** The accessible name of the navigation. */
  label: string;
  tabs: readonly Tab[];
};

/** Links to sibling pages, drawn as tabs in the header. */
export function TabNav({ label, tabs }: Props) {
  return (
    <nav aria-label={label} className="min-w-0">
      <ul className="flex flex-wrap gap-2">
        {tabs.map((tab) => (
          <li key={tab.href} className="min-w-0 max-w-full">
            <Link
              href={tab.href}
              onNavigate={tab.onOpen}
              prefetch={tab.prefetch}
              aria-current={tab.current ? "page" : undefined}
              className="wrap-anywhere flex min-h-11 items-center rounded-full border border-header-border bg-card px-4.5 py-2 font-medium text-card-foreground hover:bg-accent aria-[current=page]:border-header-selected aria-[current=page]:bg-header-selected aria-[current=page]:font-semibold aria-[current=page]:text-header-selected-foreground"
            >
              {tab.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
