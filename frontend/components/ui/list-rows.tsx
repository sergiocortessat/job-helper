import type { ReactNode, Ref } from "react";
import { Link } from "@/lib/i18n/navigation";

/** The rows of a list, divided by lines. */
export function ListRows({ ref, children }: { ref?: Ref<HTMLUListElement>; children: ReactNode }) {
  return (
    <ul ref={ref} className="[&>li]:border-b [&>li]:py-0.5">
      {children}
    </ul>
  );
}

type Props = {
  href: string;
  /** To find the row again, and put the focus back on it. */
  id: string;
  /** The row of what is open. */
  selected: boolean;
  /** When a click is about to follow the link. It can cancel that, to change only the address. */
  onNavigate: (navigation: { preventDefault: () => void }) => void;
  /** Only elements that can be inside a link. */
  children: ReactNode;
};

/** One row, which is a link as a whole. */
export function ListRow({ id, href, selected, onNavigate, children }: Props) {
  return (
    <li data-row={id}>
      <Link
        href={href}
        prefetch={false}
        scroll={false}
        onNavigate={onNavigate}
        aria-current={selected ? "true" : undefined}
        className="wrap-anywhere flex flex-col items-start gap-0.5 rounded-row border-2 border-transparent px-4 py-3.5 hover:bg-accent aria-[current]:border-foreground aria-[current]:bg-card aria-[current]:text-card-foreground"
      >
        {children}
      </Link>
    </li>
  );
}
