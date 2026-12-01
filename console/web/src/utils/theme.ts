import type { ThemeMode } from '@astryxdesign/core/theme';

const THEME_KEY = 'yys.console.theme.v1';

export function readThemePreference(): ThemeMode {
  try {
    const raw = window.localStorage.getItem(THEME_KEY);
    if (raw === 'dark' || raw === 'light') return raw;
    if (window.matchMedia?.('(prefers-color-scheme: dark)').matches) return 'dark';
  } catch {
    // ignore storage errors
  }
  return 'light';
}

export function writeThemePreference(mode: ThemeMode): void {
  try {
    window.localStorage.setItem(THEME_KEY, mode);
  } catch {
    // ignore storage errors
  }
}
