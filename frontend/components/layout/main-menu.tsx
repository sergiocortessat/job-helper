"use client";

import { Briefcase, FileText, User } from "lucide-react";
import { useTranslations } from "next-intl";
import { Link, usePathname } from "@/lib/i18n/navigation";

// Only the pages that exist. `label` is a key of the "Header" texts.
const ITEMS = [
  { href: "/jobs", label: "jobs", Icon: Briefcase },
  { href: "/profiles", label: "profiles", Icon: User },
  { href: "/cvs", label: "cvs", Icon: FileText },
] as const;

/** "page" for the page of the item, and true for the pages under it, such as /cvs/import. */
function currentIn(pathname: string, href: string) {
  if (pathname === href) return "page";
  return pathname.startsWith(`${href}/`) ? true : undefined;
}

/** At the bottom of the screen on the phone, and in the header on desktop. */
export function MainMenu() {
  const t = useTranslations("Header");
  const pathname = usePathname();

  return (
    <nav
      aria-label={t("menuLabel")}
      className="fixed inset-x-0 bottom-0 z-10 border-t bg-card pt-1.5 pr-[env(safe-area-inset-right)] pb-[calc(0.375rem+env(safe-area-inset-bottom))] pl-[env(safe-area-inset-left)] text-card-foreground lg:static lg:border-t-0 lg:bg-transparent lg:p-0 lg:text-header-foreground"
    >
      <ul className="flex lg:gap-2">
        {ITEMS.map(({ href, label, Icon }) => (
          <li key={href} className="flex-1 lg:flex-none">
            <Link
              href={href}
              aria-current={currentIn(pathname, href)}
              className="group flex h-13 flex-col items-center justify-center gap-0.5 rounded-control font-medium text-xs aria-[current]:font-semibold lg:h-11 lg:flex-row lg:rounded-full lg:px-5 lg:text-base lg:aria-[current]:bg-header-selected lg:aria-[current]:text-header-selected-foreground"
            >
              {/* On the phone, the current page also has a filled shape behind its icon. */}
              <span className="grid h-7 w-13 place-items-center rounded-full group-aria-[current]:bg-primary group-aria-[current]:text-primary-foreground lg:hidden">
                <Icon aria-hidden="true" className="size-5" />
              </span>
              {t(label)}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
