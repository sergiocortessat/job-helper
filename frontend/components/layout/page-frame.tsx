import { useTranslations } from "next-intl";
import type { ReactNode, Ref } from "react";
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
  children: ReactNode;
};

/** The header with the menu and the page title, and the content under it. */
export function PageFrame({ title, titleRef, action, tabs, children }: Props) {
  const t = useTranslations("Header");

  return (
    <>
      <header className="bg-header text-header-foreground dark:border-b">
        <div className="page-margins mx-auto flex w-full max-w-content flex-col gap-4 py-6">
          <div className="flex min-h-11 flex-wrap items-center gap-6">
            <p className="font-bold font-heading text-xl">{t("productName")}</p>
            <MainMenu />
            <div className="ml-auto">
              <ThemeSwitch />
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <h1
              ref={titleRef}
              tabIndex={-1}
              className="wrap-anywhere min-w-0 font-semibold text-page-title"
            >
              {title}
            </h1>
            {action}
          </div>
          {tabs}
        </div>
      </header>
      <main className="page-margins mx-auto w-full max-w-content py-6">{children}</main>
    </>
  );
}
