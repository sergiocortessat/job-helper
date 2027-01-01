// The light or dark choice. It stays in this browser and is never sent to the API.

export type Theme = "system" | "light" | "dark";

const STORAGE_KEY = "theme";

// The choice of this open page. Kept in memory, so it works when the storage does not, and a
// choice made in another tab waits for the next load.
let current: Theme | undefined;
const listeners = new Set<() => void>();

/**
 * Runs in the <head>, before the first paint and before the code of the app, so the page does not
 * flash in the other colours. For that reason it is a self-contained string.
 */
export const THEME_SCRIPT = `try{var t=localStorage.getItem("${STORAGE_KEY}");if(t==="light"||t==="dark")document.documentElement.setAttribute("data-theme",t)}catch(e){}`;

function readStoredTheme(): Theme {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored === "light" || stored === "dark" ? stored : "system";
  } catch {
    // Some browsers throw when the storage is blocked.
    return "system";
  }
}

export function getTheme(): Theme {
  current ??= readStoredTheme();
  return current;
}

/** With no attribute, app/globals.css follows the system setting. */
export function applyTheme(theme: Theme): void {
  if (theme === "system") {
    document.documentElement.removeAttribute("data-theme");
  } else {
    document.documentElement.setAttribute("data-theme", theme);
  }
}

export function setTheme(theme: Theme): void {
  current = theme;
  applyTheme(theme);
  try {
    if (theme === "system") {
      localStorage.removeItem(STORAGE_KEY);
    } else {
      localStorage.setItem(STORAGE_KEY, theme);
    }
  } catch {
    // Not saved: the choice still applies while the page is open.
  }
  for (const listener of listeners) {
    listener();
  }
}

export function subscribeTheme(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
