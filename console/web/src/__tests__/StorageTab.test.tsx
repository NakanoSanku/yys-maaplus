import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { MaintenanceStatus } from '../api/types';

const mocks = vi.hoisted(() => ({
  getMaintenance: vi.fn(),
  saveMaintenance: vi.fn(),
  runMaintenance: vi.fn(),
}));

vi.mock('../api/client', () => ({
  consoleApi: mocks,
}));

import { StorageTab, formatBytes } from '../views/StorageTab';

const GB = 1024 ** 3;
const POLICY = { images_days: 3, run_days: 30, runs_max_bytes: 3 * GB, native_keep: 10, native_days: 14, protect_hours: 6 };
const STATUS: MaintenanceStatus = {
  enabled: true,
  policy: POLICY,
  defaults: POLICY,
  last_result: null,
  running: false,
  usage: { runs: 12 * GB, native: 5 * GB, captures: 500 * 1024 ** 2 },
};

function renderTab(canAdmin = true) {
  const notify = vi.fn();
  render(
    <Theme theme={themes[defaultThemeSlug]} mode="light">
      <StorageTab canAdmin={canAdmin} onNotify={notify} />
    </Theme>,
  );
  return notify;
}

describe('设置 → 存储', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mocks.getMaintenance.mockResolvedValue(STATUS);
  });
  afterEach(() => cleanup());

  it('formats sizes', () => {
    expect(formatBytes(12 * GB)).toBe('12.0 GB');
    expect(formatBytes(500 * 1024 ** 2)).toBe('500 MB');
  });

  it('shows usage and needs a preview before 立即清理, then confirms', async () => {
    mocks.runMaintenance.mockImplementation(async (dry: boolean) => ({
      dry_run: dry, freed_bytes: 2 * GB, images_removed: 4, runs_removed: 0, logs_removed: 7,
      runs_bytes_after: GB, finished_at: '2026-11-15T10:00:00+0800', errors: [],
      actions: ['删除调试截图 runs\\a\\images (500 MB)'],
    }));
    const notify = renderTab();
    expect(await screen.findByText('12.0 GB')).toBeInTheDocument();
    const runButton = screen.getByRole('button', { name: '立即清理' });
    expect(runButton).toHaveAttribute('aria-disabled', 'true');

    fireEvent.click(screen.getByRole('button', { name: '预览清理' }));
    expect(await screen.findByTestId('storage-preview')).toHaveTextContent('预计腾出 2.0 GB');
    expect(mocks.runMaintenance).toHaveBeenCalledWith(true);

    fireEvent.click(screen.getByRole('button', { name: '立即清理' }));
    fireEvent.click(await screen.findByRole('button', { name: '确认删除' }));
    await waitFor(() => expect(mocks.runMaintenance).toHaveBeenCalledWith(false));
    await waitFor(() => expect(notify).toHaveBeenCalledWith(expect.stringContaining('清理完成'), false));
  });

  it('disables every control for a phone session', async () => {
    renderTab(false);
    await screen.findByText('12.0 GB');
    expect(screen.getByText('清理设置请在电脑上操作。')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '预览清理' })).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByRole('button', { name: '保存设置' })).toHaveAttribute('aria-disabled', 'true');
  });
});
