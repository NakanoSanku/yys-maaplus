import { fireEvent, render, screen, within } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { describe, expect, it } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { LogEntry } from '../api/types';
import { VirtualizedLogPane } from '../components/VirtualizedLogPane';

function makeEntries(count: number): LogEntry[] {
  const result: LogEntry[] = [];
  for (let i = 1; i <= count; i++) {
    const isErr = i % 100 === 0;
    result.push({
      seq: i,
      ts: '2026-11-14T10:00:00.000+08:00',
      device_id: 'dev1',
      level: isErr ? 'ERROR' : 'INFO',
      logger: 'yys.test',
      task: isErr ? 'solo' : 'daily',
      message: isErr ? `ERR_TOKEN_${i} failed` : `Normal tick line ${i}`,
      kind: 'log',
      event: '',
      fields: {},
    });
  }
  return result;
}

describe('VirtualizedLogPane', () => {
  it('keeps filtered rows visible when auto-scroll is paused far down the buffer', () => {
    render(<Theme theme={themes[defaultThemeSlug]} mode="dark">
      <VirtualizedLogPane deviceId="dev1" entries={makeEntries(20000)} />
    </Theme>);
    const viewport = screen.getByTestId('log-viewport');
    viewport.scrollTop = 100000;
    fireEvent.scroll(viewport);
    expect(screen.getByRole('switch', { name: '自动滚动' })).not.toBeChecked();
    fireEvent.change(screen.getByPlaceholderText('筛选关键词或任务名...'),
      { target: { value: 'ERR_TOKEN_19900' } });
    expect(screen.getByText('ERR_TOKEN_19900 failed')).toBeInTheDocument();
    expect(viewport.scrollTop).toBe(0);
  });
  it('virtualizes 20000 log lines and filters by search text', () => {
    const entries = makeEntries(20000);
    render(
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <VirtualizedLogPane deviceId="dev1" entries={entries} />
      </Theme>,
    );

    expect(screen.getByText('20000 条')).toBeInTheDocument();
    const initialRows = screen.getAllByTestId('virtualized-log-row');
    expect(initialRows.length).toBeGreaterThan(0);
    expect(initialRows.length).toBeLessThan(80);

    const searchInput = screen.getByPlaceholderText('筛选关键词或任务名...');
    fireEvent.change(searchInput, { target: { value: 'ERR_TOKEN_19900' } });

    expect(screen.getByText('1 / 20000 条')).toBeInTheDocument();
    expect(screen.getByText('ERR_TOKEN_19900 failed')).toBeInTheDocument();
  });

  it('pauses auto-scroll when scrolled upward away from bottom', () => {
    const entries = makeEntries(500);
    render(
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <VirtualizedLogPane deviceId="dev1" entries={entries} />
      </Theme>,
    );

    const switchInput = screen.getByRole('switch', { name: '自动滚动' });
    expect(switchInput).toBeChecked();

    const viewport = screen.getByTestId('log-viewport');
    Object.defineProperty(viewport, 'clientHeight', { value: 440, configurable: true });
    viewport.scrollTop = 0;
    fireEvent.scroll(viewport);

    expect(switchInput).not.toBeChecked();
  });

  it('keeps auto-scroll enabled when new log rows append and scroll event lands at bottom', () => {
    const initial = makeEntries(100);
    const { rerender } = render(
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <VirtualizedLogPane deviceId="dev1" entries={initial} />
      </Theme>,
    );

    const switchInput = screen.getByRole('switch', { name: '自动滚动' });
    expect(switchInput).toBeChecked();

    const viewport = screen.getByTestId('log-viewport');
    Object.defineProperty(viewport, 'clientHeight', { value: 360, configurable: true });
    const next = makeEntries(105);
    rerender(
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <VirtualizedLogPane deviceId="dev1" entries={next} />
      </Theme>,
    );

    // Simulate async browser scroll landing near bottom target after append.
    viewport.scrollTop = 105 * 24 - 360;
    fireEvent.scroll(viewport);
    expect(switchInput).toBeChecked();
  });

  it('applies the task shortcut to visible and downloadable warnings and opens full details', () => {
    const entries = makeEntries(100);
    entries.push({ ...entries[0], seq: 101, task: 'solo', level: 'WARNING', message: '等待中的识别提示' });
    entries.push({ ...entries[0], seq: 102, task: 'mail', level: 'ERROR', message: '另一个任务的错误' });
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <VirtualizedLogPane deviceId="dev1" entries={entries} focus={{ task: 'solo', problemsOnly: true }} />
    </Theme>);
    const problemToggle = screen.getByRole('button', { name: '仅看异常' });
    expect(problemToggle).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByText('2 / 102 条')).toBeInTheDocument();
    expect(screen.queryByText('另一个任务的错误')).not.toBeInTheDocument();
    const download = new URL(screen.getByRole('link', { name: '下载' }).getAttribute('href')!, 'http://localhost');
    expect(download.searchParams.get('task')).toBe('solo');
    expect(download.searchParams.get('level')).toBe('WARNING,ERROR,CRITICAL');
    fireEvent.click(screen.getByRole('button', { name: /等待中的识别提示/ }));
    const detail = screen.getByRole('region', { name: '日志详情' });
    expect(within(detail).getByText('等待中的识别提示')).toBeInTheDocument();
    fireEvent.click(within(detail).getByRole('button', { name: '收起详情' }));
    expect(detail).not.toBeInTheDocument();
  });

  it('opens the selected run screenshot on the phone and returns to its log detail', async () => {
    const base = makeEntries(100)[99];
    const entries = [
      { ...base, seq: 1, run_id: 'old', message: '同任务上次的错误' },
      { ...base, seq: 2, run_id: 'chosen', message: '本次结算超时', fields: {
        traceback: 'diagnostic stack', report_path: 'D:\\runs\\chosen\\failures\\本次故障\\summary.md',
      } },
      { ...base, seq: 3, run_id: 'chosen', level: 'INFO', message: '开始挑战' },
    ];
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <VirtualizedLogPane deviceId="dev1" entries={entries} isPhone focus={{ task: 'solo', problemsOnly: true, runId: 'chosen' }} />
    </Theme>);
    expect(screen.getByText('1 / 2 条')).toBeInTheDocument();
    expect(screen.queryByText('同任务上次的错误')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /本次结算超时/ }));
    const detail = within(screen.getByTestId('log-viewport')).getByRole('region', { name: '日志详情' });
    const openScreenshot = within(detail).getByRole('button', { name: '查看故障截图' });
    expect(screen.queryByRole('img', { name: '故障截图' })).not.toBeInTheDocument();
    fireEvent.click(openScreenshot);
    const viewer = within(await screen.findByRole('dialog', { name: '故障截图' }));
    const screenshot = viewer.getByRole('img', { name: '故障截图' });
    const image = new URL(screenshot.getAttribute('src')!, 'http://localhost');
    expect(image.pathname).toBe('/api/devices/dev1/logs/failure-image');
    expect(image.searchParams.get('run_id')).toBe('chosen');
    expect(image.searchParams.get('report_id')).toBe('本次故障');
    Object.defineProperties(screenshot, { naturalWidth: { value: 1280 }, naturalHeight: { value: 720 } });
    fireEvent.load(screenshot);
    fireEvent.click(viewer.getByRole('button', { name: '原始尺寸' }));
    expect(screenshot).toHaveStyle({ width: '1280px', height: '720px' });
    fireEvent.click(viewer.getByRole('button', { name: '返回日志' }));
    expect(screen.queryByRole('dialog', { name: '故障截图' })).not.toBeInTheDocument();
    expect(screen.getByRole('region', { name: '日志详情' })).toBe(detail);
    expect(screen.getByRole('button', { name: /本次结算超时/ })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(openScreenshot);
    const reopened = within(await screen.findByRole('dialog', { name: '故障截图' }));
    fireEvent.error(reopened.getByRole('img', { name: '故障截图' }));
    expect(reopened.getByText('故障截图暂不可用')).toHaveAttribute('role', 'status');
    fireEvent.click(reopened.getByRole('button', { name: '返回日志' }));
    fireEvent.click(screen.getByRole('button', { name: '日志操作' }));
    const download = new URL(screen.getByRole('link', { name: '下载' }).getAttribute('href')!, 'http://localhost');
    expect(download.searchParams.get('run_id')).toBe('chosen');
    expect(download.searchParams.get('task')).toBe('solo');
    fireEvent.click(screen.getByRole('button', { name: '查看全部运行' }));
    expect(screen.getByText('同任务上次的错误')).toBeInTheDocument();
  });

  it('searches the phone task list and combines the task and severity filters', async () => {
    const entries = makeEntries(25).map((entry, index) => ({ ...entry, task: `其他任务 ${index + 1}` }));
    entries.push({ ...entries[0], seq: 26, task: '放置结界卡', message: '已找到可用卡种' });
    entries.push({ ...entries[0], seq: 27, task: '放置结界卡', level: 'WARNING', message: '所选卡种已用完' });
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <VirtualizedLogPane deviceId="dev1" entries={entries} isPhone />
    </Theme>);
    fireEvent.click(screen.getByRole('button', { name: '筛选' }));
    fireEvent.click(screen.getByRole('button', { name: /^任务/ }));
    const search = await screen.findByPlaceholderText('搜索任务名称');
    fireEvent.change(search, { target: { value: '不存在的任务' } });
    expect(await screen.findByText('没有匹配的任务')).toBeInTheDocument();
    fireEvent.change(search, { target: { value: '放置结界' } });
    fireEvent.click(await screen.findByRole('option', { name: '放置结界卡' }));
    expect(screen.getByText('2 / 27 条')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('combobox', { name: '级别' }));
    fireEvent.click(await screen.findByRole('option', { name: '警告' }));

    expect(screen.getByText('1 / 27 条')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /所选卡种已用完/ }));
    expect(screen.getByRole('region', { name: '日志详情' })).toHaveTextContent('所选卡种已用完');
    expect(screen.getByText('警告 · 放置结界卡')).toBeInTheDocument();
    expect(screen.queryByText('已找到可用卡种')).not.toBeInTheDocument();
  });

  it('keeps phone filters when opening details and clears them within the selected run', () => {
    const base = makeEntries(100)[99];
    const entries = [
      { ...base, seq: 1, run_id: 'old', message: '上一次结算超时' },
      { ...base, seq: 2, run_id: 'current', message: '本次结算超时' },
      { ...base, seq: 3, run_id: 'current', level: 'INFO', task: 'daily', message: '本次领取奖励' },
    ];
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <VirtualizedLogPane deviceId="dev1" entries={entries} isPhone runId="current"
        focus={{ task: 'solo', problemsOnly: true }} />
    </Theme>);
    const filters = screen.getByRole('button', { name: '筛选' });
    const search = () => screen.getByRole('textbox', { name: '搜索日志' });
    fireEvent.click(filters);
    fireEvent.change(search(), { target: { value: '结算' } });
    const origin = screen.getByRole('button', { name: /本次结算超时/ });
    fireEvent.click(origin);

    expect(filters).toHaveAttribute('aria-expanded', 'false');
    expect(screen.getByText('“结算”')).toBeInTheDocument();
    expect(screen.getByRole('region', { name: '日志详情' })).toHaveTextContent('本次结算超时');
    fireEvent.click(screen.getByRole('button', { name: '收起详情' }));
    expect(origin).toHaveFocus();
    expect(screen.getByText('“结算”')).toBeInTheDocument();
    fireEvent.click(origin);
    fireEvent.click(filters);
    expect(search()).toHaveValue('结算');
    fireEvent.click(filters);
    fireEvent.click(screen.getByRole('button', { name: '清除筛选' }));

    expect(screen.queryByRole('region', { name: '日志详情' })).not.toBeInTheDocument();
    expect(screen.getByText('本次领取奖励')).toBeInTheDocument();
    expect(screen.queryByText('上一次结算超时')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: '仅看异常' })).toHaveAttribute('aria-pressed', 'false');
  });

  it('jumps to the current run failure in an earlier phone log page', () => {
    const base = { ...makeEntries(100)[99], run_id: 'current' };
    const entries = [
      { ...base, seq: 1, event: 'task.failed', message: '结算超时，保存故障报告' },
      ...Array.from({ length: 202 }, (_, index) => ({
        ...base, seq: index + 2, level: 'WARNING', message: `结束阶段提示 ${index + 1}`,
      })),
      { ...base, seq: 204, event: 'task.failed', fields: { retry_scheduled: true }, message: '重试提示' },
      { ...base, seq: 205, run_id: 'another', event: 'task.failed', message: '另一运行的故障' },
    ];
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <VirtualizedLogPane deviceId="dev1" entries={entries} isPhone runId="current"
        focus={{ task: 'solo', problemsOnly: true }} />
    </Theme>);

    expect(screen.queryByText('结算超时，保存故障报告')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '定位故障' }));
    const detail = screen.getByRole('region', { name: '日志详情' });
    expect(detail).toHaveTextContent('结算超时，保存故障报告');
    expect(detail).toHaveFocus();
    expect(screen.getAllByTestId('mobile-log-row')).toHaveLength(200);
    expect(screen.queryByText('另一运行的故障')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '回到最新' }));
    expect(screen.queryByRole('region', { name: '日志详情' })).not.toBeInTheDocument();
  });

  it('keeps phone history paged and leaves open details in place when live logs arrive', () => {
    const history = (count: number) => (
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <VirtualizedLogPane deviceId="dev1" entries={makeEntries(count)} isPhone />
      </Theme>
    );
    const { rerender } = render(history(485));
    const page = () => screen.getAllByTestId('mobile-log-row');
    expect(page()).toHaveLength(200);
    expect(page()[0]).toHaveTextContent('Normal tick line 286');

    fireEvent.click(screen.getByRole('button', { name: '更早日志' }));
    expect(page()).toHaveLength(200);
    expect(page()[0]).toHaveTextContent('Normal tick line 86');
    fireEvent.click(screen.getByRole('button', { name: '更早日志' }));
    expect(page()).toHaveLength(85);
    expect(screen.getByRole('button', { name: '更早日志' })).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(screen.getByRole('button', { name: '较新日志' }));
    expect(page()[0]).toHaveTextContent('Normal tick line 86');
    fireEvent.click(screen.getByRole('button', { name: '回到最新' }));
    expect(page()[0]).toHaveTextContent('Normal tick line 286');

    fireEvent.click(screen.getByRole('button', { name: /ERR_TOKEN_300 failed/ }));
    rerender(history(965));
    expect(page()).toHaveLength(200);
    expect(page()[0]).toHaveTextContent('Normal tick line 286');
    expect(within(screen.getByRole('region', { name: '日志详情' })).getByText('ERR_TOKEN_300 failed')).toBeInTheDocument();
    const newer = screen.getByRole('button', { name: '较新日志' });
    fireEvent.click(newer);
    expect(page()[0]).toHaveTextContent('Normal tick line 486');
    fireEvent.click(newer);
    fireEvent.click(newer);
    expect(page()).toHaveLength(80);
    expect(page()[0]).toHaveTextContent('Normal tick line 886');
    fireEvent.click(screen.getByRole('button', { name: '回到最新' }));
    expect(page()).toHaveLength(200);
    expect(page().at(-1)).toHaveTextContent('Normal tick line 965');
    expect(screen.queryByRole('region', { name: '日志详情' })).not.toBeInTheDocument();
  });
});
