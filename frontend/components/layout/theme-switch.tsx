"use client";

import { Moon, Sun, SunMoon } from "lucide-react";
import { useTranslations } from "next-intl";
import { useLayoutEffect, useSyncExternalStore } from "react";
import { ChoiceMenu } from "@/components/ui/choice-menu";
import { applyTheme, getTheme, setTheme, subscribeTheme, type Theme } from "@/lib/theme";

const ICONS = [
  { value: "system", Icon: SunMoon },
  { value: "light", Icon: Sun },
  { value: "dark", Icon: Moon },
] as const;

// The server does not know the stored choice. React uses this for the first render too.
const serverTheme = (): Theme => "system";

/** The button that chooses between the system setting, light and dark. */
export function ThemeSwitch() {
  const t = useTranslations("Header");
  const theme = useSyncExternalStore(subscribeTheme, getTheme, serverTheme);

  // React in development can drop the attributes of <html> that the script in the head set.
  useLayoutEffect(() => applyTheme(getTheme()), []);

  const options = ICONS.map(({ value, Icon }) => ({ value, Icon, label: t(`themes.${value}`) }));

  return (
    <ChoiceMenu
      label={t("theme", { choice: t(`themes.${theme}`) })}
      value={theme}
      onChange={setTheme}
      options={options}
    />
  );
}
