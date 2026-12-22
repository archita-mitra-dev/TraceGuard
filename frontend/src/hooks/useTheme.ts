import { useCallback, useEffect, useState } from "react";
import type { Theme } from "../types";

const readStoredTheme = (): Theme => {
  try {
    return localStorage.getItem("tg_theme") === "light" ? "light" : "dark";
  } catch {
    return "dark";
  }
};

export function useTheme() {
  const [theme, setThemeState] = useState<Theme>(readStoredTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("tg_theme", theme);
    } catch {
      /* storage unavailable */
    }
  }, [theme]);

  const setTheme = useCallback((next: Theme) => setThemeState(next), []);
  const toggleTheme = useCallback(() => setThemeState((t) => (t === "dark" ? "light" : "dark")), []);
  return { theme, setTheme, toggleTheme };
}
