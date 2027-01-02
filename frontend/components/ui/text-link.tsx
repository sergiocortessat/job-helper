import type { ReactNode } from "react";
import { Link } from "@/lib/i18n/navigation";

// Underlined, and at least 24 high so that it can be tapped.
const LOOK =
  "wrap-anywhere inline-flex min-h-6 items-center underline underline-offset-4 hover:decoration-2";

type Props = {
  href: string;
  children: ReactNode;
} & (
  | {
      /** A page of another site. It opens in a new tab, which learns nothing of this one. */
      external: true;
    }
  | {
      /** A page of this app, drawn larger: the name of an entry of a list. */
      external?: false;
      /** When a click is about to follow it. It can cancel that. */
      onNavigate: (navigation: { preventDefault: () => void }) => void;
    }
);

/** A link inside a text or a list. */
export function TextLink(props: Props) {
  const { href, children } = props;

  if (props.external) {
    return (
      <a href={href} target="_blank" rel="noopener noreferrer" className={LOOK}>
        {children}
      </a>
    );
  }
  return (
    <Link
      href={href}
      prefetch={false}
      scroll={false}
      onNavigate={props.onNavigate}
      className={`${LOOK} text-base`}
    >
      {children}
    </Link>
  );
}
