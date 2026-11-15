import type { TipId } from './defaults';

const GUIDE_PROGRESS_KEY = 'yys-console-guide-progress';
const DISMISSED_TIPS_KEY = 'yys-console-dismissed-tips';
const LOGS_OPEN_KEY = 'yys-console-logs-open';
const THEME_KEY = 'yys-console-theme';

export interface GuideProgress {
  completed: boolean;
  dismissed: boolean;
  currentStep: number;
}

const DEFAULT_GUIDE_PROGRESS: GuideProgress = {
  completed: false,
  dismissed: false,
  currentStep: 0,
};

const memoryFallback = new Map<string, string>();
const failedWrites = new Set<string>();

function safeGetItem(key: string): string | null {
  if (failedWrites.has(key)) return memoryFallback.get(key) ?? null;
  try {
    const value = window.localStorage.getItem(key);
    if (value !== null) {
      memoryFallback.set(key, value);
      return value;
    }
  } catch {
    // Fallback to in-memory store when storage is restricted.
  }
  return memoryFallback.get(key) ?? null;
}

function safeSetItem(key: string, value: string): void {
  memoryFallback.set(key, value);
  try {
    window.localStorage.setItem(key, value);
    failedWrites.delete(key);
  } catch {
    failedWrites.add(key);
    // Ignore storage quota or security errors; session fallback remains active.
  }
}

function safeRemoveItem(key: string): void {
  memoryFallback.delete(key);
  try {
    window.localStorage.removeItem(key);
    failedWrites.delete(key);
  } catch {
    failedWrites.add(key);
    // Ignore restricted storage environments.
  }
}

export function resetMemoryStorageForTests(): void {
  memoryFallback.clear();
  failedWrites.clear();
}

export function readGuideProgress(): GuideProgress {
  const raw = safeGetItem(GUIDE_PROGRESS_KEY);
  if (!raw) return { ...DEFAULT_GUIDE_PROGRESS };
  try {
    const parsed = JSON.parse(raw) as Partial<GuideProgress>;
    const step = typeof parsed.currentStep === 'number' && Number.isFinite(parsed.currentStep)
      ? Math.max(0, Math.min(4, Math.trunc(parsed.currentStep)))
      : 0;
    return {
      completed: Boolean(parsed.completed),
      dismissed: Boolean(parsed.dismissed),
      currentStep: step,
    };
  } catch {
    return { ...DEFAULT_GUIDE_PROGRESS };
  }
}

export function writeGuideProgress(progress: GuideProgress): void {
  safeSetItem(GUIDE_PROGRESS_KEY, JSON.stringify(progress));
}

export function resetGuideProgress(): GuideProgress {
  const next = { ...DEFAULT_GUIDE_PROGRESS };
  writeGuideProgress(next);
  return next;
}

export function readDismissedTips(): Set<TipId> {
  const raw = safeGetItem(DISMISSED_TIPS_KEY);
  if (!raw) return new Set();
  try {
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return new Set();
    return new Set(parsed.filter((item): item is TipId => typeof item === 'string'));
  } catch {
    return new Set();
  }
}

export function dismissTipInStorage(tipId: TipId): Set<TipId> {
  const next = readDismissedTips();
  next.add(tipId);
  safeSetItem(DISMISSED_TIPS_KEY, JSON.stringify([...next]));
  return next;
}

export function clearDismissedTipsInStorage(): Set<TipId> {
  safeRemoveItem(DISMISSED_TIPS_KEY);
  return new Set();
}

export function readLogsOpenPreference(): boolean {
  return safeGetItem(LOGS_OPEN_KEY) === 'true';
}

export function writeLogsOpenPreference(isOpen: boolean): void {
  safeSetItem(LOGS_OPEN_KEY, isOpen ? 'true' : 'false');
}

export function readThemePreference(): 'light' | 'dark' {
  const stored = safeGetItem(THEME_KEY);
  if (stored === 'dark' || stored === 'light') return stored;
  // No explicit choice yet: follow the system, so a phone in dark mode opens dark.
  try {
    return typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches
      ? 'dark' : 'light';
  } catch {
    return 'light';
  }
}

export function writeThemePreference(theme: 'light' | 'dark'): void {
  safeSetItem(THEME_KEY, theme);
}
