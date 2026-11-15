import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import {
  clearDismissedTipsInStorage, dismissTipInStorage, readDismissedTips,
  readGuideProgress, resetMemoryStorageForTests, writeGuideProgress,
} from '../guide/storage';

beforeEach(() => { localStorage.clear(); resetMemoryStorageForTests(); });
afterEach(() => { vi.restoreAllMocks(); });

it('retains completion when reads work but writes exceed storage quota', () => {
  writeGuideProgress({ completed: false, dismissed: false, currentStep: 0 });
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('QuotaExceededError'); });
  writeGuideProgress({ completed: true, dismissed: false, currentStep: 4 });
  expect(readGuideProgress()).toEqual({ completed: true, dismissed: false, currentStep: 4 });
});

it('retains tip resets when removal fails but stale stored values remain readable', () => {
  dismissTipInStorage('logs');
  vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { throw new Error('SecurityError'); });
  clearDismissedTipsInStorage();
  expect(readDismissedTips().size).toBe(0);
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('QuotaExceededError'); });
  dismissTipInStorage('safe_mode');
  dismissTipInStorage('start_button');
  expect([...readDismissedTips()]).toEqual(['safe_mode', 'start_button']);
});
