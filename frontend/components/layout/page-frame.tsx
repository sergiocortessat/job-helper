import { useTranslations } from "next-intl";
import type { ReactNode, Ref } from "react";
import { cn } from "@/lib/utils";
import { MainMenu } from "./main-menu";
import { ThemeSwitch } from "./theme-switch";

type Props = {
  title: string;
  /** Lets a page move the focus to its title. */
  titleRef?: Ref<HTMLHeadingElement>;
  /** The main action of the page, at the end of the title line. */
  action?: ReactNode;
  /** Links to sibling pages, in a row under the title. */
  tabs?: ReactNode;
  /** On desktop, scrolling down hides the header except a thin bar with the tabs. */
  stickyTabs?: boolean;
  /** On the phone, only the menu of the header: the content has its own title. */
  menuOnlyOnPhone?: boolean;
  children: ReactNode;
};

const WIDTH = "page-margins mx-auto flex w-full max-w-content flex-col gap-4";

/** The header with the menu and the page title, and the content under it. */
export function PageFrame(props: Props) {
  const { title, titleRef, action, tabs, stickyTabs, menuOnlyOnPhone, children } = props;
  const t = useTranslations("Header");
  // The boxes of the header go away and the menu, which is fixed on the phone, stays.
  const noBox = menuOnlyOnPhone && "max-lg:contents";
  const gone = menuOnlyOnPhone && "max-lg:hidden";

  return (
    <>
      <header
        className={cn(
          "text-header-foreground",
          // With a bar that stays, the parts of the header are placed in the page one by one.
          stickyTabs ? "contents" : "bg-header dark:border-b",
          noBox,
        )}
      >
        {/* The ground is as wide as the page, and what is on it keeps the margins. */}
        <div
          className={cn(stickyTabs && "bg-header", stickyTabs && !tabs && "dark:border-b", noBox)}
        >
          <div className={cn(WIDTH, "py-6", stickyTabs && tabs && "pb-4", noBox)}>
            <div className={cn("flex min-h-11 flex-wrap items-center gap-6", noBox)}>
              <p className={cn("font-bold font-heading text-xl", gone)}>{t("productName")}</p>
              <MainMenu />
              <div className={cn("ml-auto", gone)}>
                <ThemeSwitch />
              </div>
            </div>
            <div className={cn("flex flex-wrap items-center justify-between gap-4", gone)}>
              <h1
                ref={titleRef}
                tabIndex={-1}
                className="wrap-anywhere min-w-0 font-semibold text-page-title"
              >
                {title}
              </h1>
              {action}
            </div>
            {!stickyTabs && tabs}
          </div>
        </div>
        {stickyTabs && tabs && (
          <div
            data-sticky-tabs
            className={cn("z-20 bg-header lg:sticky lg:top-0 dark:border-b", gone)}
          >
            <div className={cn(WIDTH, "pb-4 lg:py-2")}>{tabs}</div>
          </div>
        )}
      </header>
      <main className="page-margins mx-auto w-full max-w-content py-6">{children}</main>
    </>
  );
}
