import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ConsoleSnapshot, ConsoleWsEvent, LogEntry, QueueItem } from '../api/types';
import { mergeLogEntries } from '../api/logBuffer';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';
import { resetMemoryStorageForTests } from '../guide/storage';
import { App } from '../App';

const mocks = vi.hoisted(() => ({
  snapshot: vi.fn(),
  uiConfig: vi.fn(),
  connect: vi.fn(),
  toast: vi.fn(),
  queue: vi.fn(),
  logs: vi.fn(),
  schedules: vi.fn(),
  discover: vi.fn(),
  enqueue: vi.fn(),
  applyPreset: vi.fn(),
  reorder: vi.fn(),
  retry: vi.fn(),
  control: vi.fn(),
}));

vi.mock('../api/client', () => ({
  consoleApi: {
    getSnapshot: mocks.snapshot,
    getUiConfig: mocks.uiConfig,
    getQueue: mocks.queue,
    getLogs: mocks.logs,
    listSchedules: mocks.schedules,
    discoverDevices: mocks.discover,
    enqueue: mocks.enqueue,
    applyPreset: mocks.applyPreset,
    reorderQueue: mocks.reorder,
    retryQueueItem: mocks.retry,
    controlDevice: mocks.control,
    screenshotUrl: () => '',
    logsDownloadUrl: () => '',
  },
  connectConsoleWs: mocks.connect,
}));
vi.mock('@astryxdesign/core/Toast', () => ({ useToast: () => mocks.toast, ToastViewport: () => null }));

const empty: ConsoleSnapshot = {
  tasks: [],
  devices: [],
  presets: [],
  queues: {},
  schedules: {
    rules: [],
    missed: [],
    foster: {
      auto_refoster: false,
      device_id: '',
      auto_start: false,
      last_triggered_due: '',
      missed_due_at: '',
      exists: false,
      path: '',
      next_due_epoch: 0,
      next_due_at: '',
      reason: '',
    },
  },
};

const device = {
  id: 'd1',
  name: 'Original',
  serial: 'fake',
  identity: 'fake',
  adb_path: 'adb',
  config_file: 'config.toml',
  enabled: true,
  safe_mode: false,
  last_error: '',
  queue_length: 0,
  pending_count: 0,
  next_schedule_at: '',
  worker: {
    device_id: 'd1',
    state: 'idle' as const,
    last_error: '',
    current_item: null,
    has_screenshot: false,
    last_screenshot_at: '',
  },
};

const queuedMail: QueueItem = {
  id: 'mail-1', task: 'mail', task_name: '领取邮箱', times: 1, options: {},
  status: 'pending', completed: 0, result: null, error: '', report_path: '',
  created_at: '', started_at: '', finished_at: '', schedule_id: '',
};

function entry(seq: number, message = `line-${seq}`): LogEntry {
  return {
    seq,
    ts: '',
    device_id: 'd1',
    level: 'INFO',
    logger: 'yys',
    task: 'solo',
    message,
    kind: 'log',
    event: '',
    fields: {},
  };
}

let emit: (event: ConsoleWsEvent) => void;
let setConnected: (connected: boolean) => void;

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  resetMemoryStorageForTests();
  mocks.snapshot.mockResolvedValue(empty);
  mocks.uiConfig.mockResolvedValue(DEFAULT_UI_CONFIG);
  mocks.queue.mockResolvedValue({ items: [] });
  mocks.logs.mockResolvedValue({ entries: [] });
  mocks.schedules.mockResolvedValue(empty.schedules);
  mocks.discover.mockResolvedValue({ groups: [] });
  mocks.enqueue.mockReset();
  mocks.connect.mockImplementation(({ onEvent, onStatusChange }) => {
    emit = onEvent;
    setConnected = onStatusChange;
    return () => {};
  });
});

describe('console protocol', () => {
  it('opens the queue from the initial socket snapshot with no HTTP snapshot', async () => {
    render(<App />);
    await screen.findByText('正在读取设备和队列…');
    await waitFor(() => expect(mocks.connect).toHaveBeenCalled());
    act(() => {
      setConnected(true);
      emit({ type: 'snapshot', ...empty, devices: [device], queues: { d1: [queuedMail] } });
    });
    expect(await screen.findByTestId(`queue-item-${queuedMail.id}`)).toBeInTheDocument();
    expect(mocks.snapshot).not.toHaveBeenCalled();
  });

  it('falls back when the socket closes during startup and drops its late HTTP reply', async () => {
    let finishHttp!: (snapshot: ConsoleSnapshot) => void;
    mocks.snapshot.mockImplementationOnce(() => new Promise((resolve) => { finishHttp = resolve; }));
    render(<App />);
    await screen.findByText('正在读取设备和队列…');
    await waitFor(() => expect(mocks.connect).toHaveBeenCalled());
    act(() => setConnected(false));
    const [[signal]] = mocks.snapshot.mock.calls;
    expect(signal.aborted).toBe(false);
    act(() => {
      setConnected(true);
      emit({ type: 'snapshot', ...empty, devices: [device], queues: { d1: [queuedMail] } });
    });
    expect(signal.aborted).toBe(true);
    await act(async () => finishHttp({ ...empty, devices: [{ ...device, name: '过期设备' }] }));
    expect(await screen.findByTestId(`queue-item-${queuedMail.id}`)).toBeInTheDocument();
    expect(screen.queryByText('过期设备')).not.toBeInTheDocument();
  });

  it.each([false, true])('uses the scoped start acknowledgement without a full refresh (live event %s)', async (liveEvent) => {
    const starting = { ...device.worker, state: 'starting' as const };
    let acknowledge!: (reply: typeof starting) => void;
    mocks.control.mockImplementationOnce(() => new Promise((resolve) => { acknowledge = resolve; }));
    render(<App />);
    await screen.findByText('正在读取设备和队列…');
    await waitFor(() => expect(mocks.connect).toHaveBeenCalled());
    act(() => {
      setConnected(true);
      emit({ type: 'snapshot', ...empty, devices: [device], queues: { d1: [queuedMail] } });
    });

    fireEvent.click(await screen.findByRole('button', { name: '开始' }));
    expect(mocks.control).toHaveBeenCalledExactlyOnceWith('d1', 'start');
    if (liveEvent) act(() => emit({ type: 'device_state', ...device.worker, state: 'running' }));
    await act(async () => acknowledge(starting));
    expect(screen.getByRole('button', { name: liveEvent ? '暂停' : '启动中…' })).toBeInTheDocument();
    expect(mocks.snapshot).not.toHaveBeenCalled();
  });

  it('starts a retry from the live queue without fetching a global snapshot or reverting newer rows', async () => {
    const failed = { ...queuedMail, status: 'failed' as const };
    const concurrent = { ...queuedMail, id: 'concurrent', task_name: '已收到的其他任务' };
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], queues: { d1: [failed] } });
    mocks.queue.mockResolvedValue({ items: [failed] });
    let finishRetry!: (value: { items: QueueItem[] }) => void;
    mocks.retry.mockImplementationOnce(() => new Promise((resolve) => { finishRetry = resolve; }));
    mocks.control.mockResolvedValueOnce(device.worker);
    render(<App />);
    const retry = await screen.findByRole('button', { name: '重试' });
    act(() => setConnected(true));
    fireEvent.click(retry);
    expect(mocks.retry).toHaveBeenCalledWith('d1', failed.id);
    act(() => emit({ type: 'queue_updated', device_id: 'd1', items: [queuedMail, concurrent] }));

    await act(async () => finishRetry({ items: [queuedMail] }));
    expect(mocks.control).toHaveBeenCalledWith('d1', 'start');
    expect(screen.getByText(concurrent.task_name)).toBeInTheDocument();
    expect(mocks.snapshot).toHaveBeenCalledTimes(1);
  });

  it('keeps a live claim ahead of an earlier queue edit response', async () => {
    const other = { ...queuedMail, id: 'second-mail' };
    const before = [queuedMail, other];
    const running = { ...queuedMail, status: 'running' as const, attempt_id: 'new-attempt' };
    let finishEdit!: (response: { items: QueueItem[] }) => void;
    mocks.reorder.mockImplementationOnce(() => new Promise((resolve) => { finishEdit = resolve; }));
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], queues: { d1: before } });
    mocks.queue.mockResolvedValue({ items: before });
    render(<App />);

    const row = await screen.findByTestId(`queue-item-${queuedMail.id}`);
    act(() => setConnected(true));
    fireEvent.click(within(row).getByRole('button', { name: /下移/ }));
    expect(mocks.reorder).toHaveBeenCalledExactlyOnceWith('d1', [other.id, queuedMail.id]);
    act(() => emit({ type: 'queue_updated', device_id: 'd1', items: [other, running] }));
    await act(async () => finishEdit({ items: [other, queuedMail] }));
    expect(row).toHaveAttribute('data-status', 'running');
  });

  it('syncs active queue progress from device state for the matching attempt only', async () => {
    const running = { ...queuedMail, status: 'running' as const, attempt_id: 'first', progress_target: 5, run_id: 'run-1' };
    const worker = { ...device.worker, state: 'running' as const, current_item: running };
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [{ ...device, worker }], queues: { d1: [running] } });
    mocks.queue.mockResolvedValue({ items: [running] });
    render(<App />);
    const queue = within(await screen.findByTestId('queue-panel'));
    expect(queue.getByText('0/5 次')).toBeInTheDocument();
    expect(mocks.connect).toHaveBeenLastCalledWith(expect.objectContaining({ compactProgress: true }));
    act(() => setConnected(true));
    mocks.queue.mockClear();

    act(() => emit({ type: 'device_state', ...worker, current_item: { ...running, completed: 3 } }));
    expect(queue.getByText('3/5 次')).toBeInTheDocument();
    expect(screen.getByText('3 / 5 次')).toBeInTheDocument();
    act(() => emit({ type: 'queue_updated', device_id: 'd1', items: [{ ...running, attempt_id: 'second' }] }));
    expect(queue.getByText('0/5 次')).toBeInTheDocument();
    expect(mocks.queue).not.toHaveBeenCalled();
  });

  it('handles devices_updated invalidation payload directly in single-device Home view', async () => {
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device] });
    render(<App />);
    await screen.findByText('连接地址：fake', { exact: false });
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [{ ...device, name: 'Renamed' }] });
    act(() => emit({ type: 'devices_updated' }));
    await waitFor(() => expect(screen.getAllByText('Renamed').length).toBeGreaterThan(0));
    expect(mocks.snapshot).toHaveBeenCalledTimes(2);
  });

  it('merges batches without duplicates and replaces server buffers when logs panel is opened', async () => {
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device] });
    render(<App />);
    await screen.findByText('连接地址：fake', { exact: false });

    // Logs start collapsed by default; expand collapsible to inspect logs.
    fireEvent.click(screen.getByRole('button', { name: /查看日志/ }));
    await screen.findByTestId('log-viewport');

    act(() => {
      emit({ type: 'log_backlog', device_id: 'd1', entries: [entry(1), entry(2)], replace: true });
      emit({ type: 'log', device_id: 'd1', entry: entry(2) });
      emit({ type: 'log', device_id: 'd1', entry: entry(3) });
    });
    await screen.findByText('3 条');
    expect(screen.getAllByTestId('virtualized-log-row')).toHaveLength(3);
    act(() => emit({ type: 'log_backlog', device_id: 'd1', entries: [entry(1, 'new-server')], replace: true }));
    expect(screen.getByText('1 条')).toBeInTheDocument();
    expect(screen.getByText('new-server')).toBeInTheDocument();
    expect(screen.queryByText('line-3')).not.toBeInTheDocument();
  });

  it('keeps the picker open on a rejected add and uses the queue event on retry', async () => {
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], queues: { d1: [] },
      tasks: [{ key: 'mail', name: '领取邮箱', scene: '庭院', start_hint: '庭院',
        enabled_by_default: true, takes_times: false, category: 'routine' }],
    });
    mocks.enqueue.mockRejectedValueOnce(new Error('队列暂时不可用')).mockImplementationOnce(async () => {
      emit({ type: 'queue_updated', device_id: 'd1', items: [queuedMail] });
      return { item: queuedMail };
    });
    render(<App />);
    await screen.findByText('连接地址：fake', { exact: false });
    act(() => setConnected(true));
    mocks.queue.mockClear();
    mocks.logs.mockClear();

    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    const picker = await screen.findByTestId('add-task-dialog');
    fireEvent.click(within(picker).getByRole('button', { name: '加入队列' }));
    expect(await within(picker).findByText('队列暂时不可用')).toBeInTheDocument();
    fireEvent.click(within(picker).getByRole('button', { name: '重试加入' }));
    await waitFor(() => expect(screen.queryByTestId('add-task-dialog')).not.toBeInTheDocument());
    expect(within(screen.getByTestId('queue-panel')).getByText('领取邮箱')).toBeInTheDocument();
    expect(mocks.enqueue).toHaveBeenCalledTimes(2);
    expect(mocks.queue).not.toHaveBeenCalled();
    expect(mocks.logs).not.toHaveBeenCalled();
  });

  it.each([false, true])('keeps existing tasks when applying a preset (connected=%s)', async (connected) => {
    const preset = { id: 'morning', name: '晨间领取', items: [{ task: 'mail', times: 1 }] };
    const added = { ...queuedMail, id: 'preset-mail', group_id: 'morning-run', group_name: preset.name };
    const completeQueue = [queuedMail, added];
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], presets: [preset], queues: { d1: [queuedMail] } });
    mocks.queue.mockResolvedValue({ items: [queuedMail] });
    mocks.applyPreset.mockImplementationOnce(async () => {
      mocks.queue.mockResolvedValue({ items: completeQueue });
      if (connected) emit({ type: 'queue_updated', device_id: 'd1', items: completeQueue });
      return { items: [added] };
    });

    render(<App />);
    await screen.findByTestId('queue-item-mail-1');
    if (connected) act(() => setConnected(true));
    else await waitFor(() => expect(mocks.queue).toHaveBeenCalledWith('d1', expect.any(AbortSignal)));
    mocks.queue.mockClear();
    fireEvent.click(screen.getByRole('button', { name: '应用方案' }));
    const dialog = within(await screen.findByTestId('apply-preset-dialog'));
    fireEvent.click(dialog.getByRole('button', { name: '应用' }));

    expect(await screen.findByTestId('queue-item-preset-mail')).toBeInTheDocument();
    expect(screen.getByTestId('queue-item-mail-1')).toBeInTheDocument();
    expect(mocks.applyPreset).toHaveBeenCalledExactlyOnceWith('d1', preset.id);
    expect(mocks.queue).toHaveBeenCalledTimes(connected ? 0 : 1);
  });

  it('loads only the open device history and ignores a delayed read after log replacement', async () => {
    let finishLogs!: (response: { entries: LogEntry[] }) => void;
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], queues: { d1: [] } });
    mocks.queue.mockResolvedValue({ items: [queuedMail] });
    mocks.logs.mockReturnValue(new Promise((resolve) => { finishLogs = resolve; }));
    render(<App />);
    const queue = await screen.findByTestId('queue-panel');
    expect(await within(queue).findByText('领取邮箱')).toBeInTheDocument();
    expect(mocks.logs).not.toHaveBeenCalled();
    expect(mocks.connect).toHaveBeenLastCalledWith(expect.objectContaining({ logBacklog: false }));
    fireEvent.click(screen.getByRole('button', { name: /查看日志/ }));
    expect(await screen.findByText('正在读取历史日志…')).toHaveAttribute('role', 'status');
    expect(mocks.logs).toHaveBeenCalledWith('d1', { limit: 20000 }, expect.any(AbortSignal));
    act(() => {
      setConnected(true);
      emit({ type: 'log_backlog', device_id: 'd1', entries: [entry(20, '实时日志')], replace: true });
    });
    await act(async () => finishLogs({ entries: [entry(2, '较早的 HTTP 日志')] }));
    expect(screen.getByText('实时日志')).toBeInTheDocument();
    expect(screen.queryByText('较早的 HTTP 日志')).not.toBeInTheDocument();
  });

  it('retries a history error in the pane and reloads the open device on a fresh snapshot', async () => {
    const snapshot = { ...empty, devices: [device], queues: { d1: [] } };
    mocks.snapshot.mockResolvedValue(snapshot);
    mocks.logs.mockRejectedValueOnce(new Error('历史记录暂不可用'))
      .mockResolvedValueOnce({ entries: [entry(1, '首次读取内容')] })
      .mockResolvedValueOnce({ entries: [entry(1, '重连后内容')] });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: /查看日志/ }));
    expect(await screen.findByText('历史记录暂不可用')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '重试读取' }));
    expect(await screen.findByText('首次读取内容')).toBeInTheDocument();

    act(() => emit({ ...snapshot, type: 'snapshot' }));
    expect(await screen.findByText('重连后内容')).toBeInTheDocument();
    expect(screen.queryByText('首次读取内容')).not.toBeInTheDocument();
    expect(mocks.logs.mock.calls.map(([id]) => id)).toEqual(['d1', 'd1', 'd1']);
  });

  it('requests a queue run before loading the device history and reuses full history afterwards', async () => {
    const runId = 'mail-this-run';
    const finished = { ...queuedMail, status: 'done' as const, started_at: '2026-11-18T08:00:00Z', run_id: runId };
    const current = { ...entry(2, '本次运行的邮件记录'), task: finished.task_name, run_id: runId };
    const older = { ...entry(1, '往次运行的邮件记录'), task: finished.task_name, run_id: 'mail-previous' };
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], queues: { d1: [finished] } });
    mocks.queue.mockResolvedValue({ items: [finished] });
    mocks.logs.mockResolvedValueOnce({ entries: [current] }).mockResolvedValueOnce({ entries: [older, current] });
    render(<App />);

    const rowLogs = await screen.findByRole('button', { name: '查看 领取邮箱 日志' });
    expect(mocks.logs).not.toHaveBeenCalled();
    fireEvent.click(rowLogs);
    expect(await screen.findByText(current.message)).toBeInTheDocument();
    expect(mocks.logs).toHaveBeenCalledExactlyOnceWith('d1', { limit: 20000, run_id: runId }, expect.any(AbortSignal));
    expect(screen.queryByText(older.message)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '查看全部运行' }));
    expect(await screen.findByText(older.message)).toBeInTheDocument();
    expect(mocks.logs).toHaveBeenLastCalledWith('d1', { limit: 20000 }, expect.any(AbortSignal));

    fireEvent.click(rowLogs);
    expect(await screen.findByText('本次运行')).toBeInTheDocument();
    expect(screen.queryByText(older.message)).not.toBeInTheDocument();
    expect(mocks.logs).toHaveBeenCalledTimes(2);
  });

  it('opens an archived run after an empty live read and keeps it outside the live history', async () => {
    const runId = 'archived-mail';
    const finished = { ...queuedMail, status: 'done' as const, started_at: '2026-11-18T08:00:00Z', run_id: runId };
    const archived = { ...entry(1, '已经保存在磁盘的运行步骤'), task: finished.task_name, run_id: runId };
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], queues: { d1: [finished] } });
    mocks.queue.mockResolvedValue({ items: [finished] });
    mocks.logs.mockImplementation(async (_id, params) => ({ entries: params.archive ? [archived] : [] }));
    render(<App />);

    fireEvent.click(await screen.findByRole('button', { name: '查看 领取邮箱 日志' }));
    expect(await screen.findByText(archived.message)).toBeInTheDocument();
    expect(screen.getByText('归档日志')).toBeInTheDocument();
    expect(mocks.logs).toHaveBeenNthCalledWith(2, 'd1', { limit: 20000, run_id: runId, archive: true }, expect.any(AbortSignal));
    expect(screen.queryByRole('button', { name: '清空设备日志' })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '查看实时日志' }));
    expect(await screen.findByText('暂无任务日志')).toBeInTheDocument();
    expect(screen.queryByText(archived.message)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '查看 领取邮箱 日志' }));
    expect(await screen.findByText(archived.message)).toBeInTheDocument();
    expect(mocks.logs).toHaveBeenCalledTimes(3);
  });

  it('keeps the exception filter and discards a pending run response when widening the log scope', async () => {
    let finishRun!: (response: { entries: LogEntry[] }) => void;
    const failed = { ...queuedMail, status: 'failed' as const, started_at: '2026-11-18T08:00:00Z', run_id: 'failed-run' };
    const warning = { ...entry(1, '往次运行警告'), task: failed.task_name, level: 'WARNING', run_id: 'older' };
    const info = { ...entry(2, '往次运行信息'), task: failed.task_name, run_id: 'older' };
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], queues: { d1: [failed] } });
    mocks.queue.mockResolvedValue({ items: [failed] });
    mocks.logs.mockReturnValueOnce(new Promise((resolve) => { finishRun = resolve; }))
      .mockResolvedValueOnce({ entries: [warning, info] });
    render(<App />);

    fireEvent.click(await screen.findByRole('button', { name: '查看 领取邮箱 日志' }));
    expect(await screen.findByText('正在读取本次运行日志…')).toBeInTheDocument();
    const [, , signal] = mocks.logs.mock.calls[0];
    fireEvent.click(screen.getByRole('button', { name: '查看全部运行' }));
    expect(await screen.findByText(warning.message)).toBeInTheDocument();
    expect(signal.aborted).toBe(true);
    expect(screen.queryByText(info.message)).not.toBeInTheDocument();
    await act(async () => finishRun({ entries: [{ ...warning, seq: 3, message: '超时返回的运行日志', run_id: failed.run_id }] }));
    expect(screen.queryByText('超时返回的运行日志')).not.toBeInTheDocument();
  });

  it('opens the failing device and exact run from the failure notification', async () => {
    const other = { ...device, id: 'd2', name: '副设备', worker: { ...device.worker, device_id: 'd2' } };
    const failed: QueueItem = { ...queuedMail, status: 'failed', error: '等待收件完成超时', run_id: 'mail-failed' };
    const warning = { ...entry(2, '本次收件失败'), device_id: 'd2', task: failed.task_name, level: 'WARNING', run_id: failed.run_id };
    const old = { ...warning, seq: 1, run_id: 'previous-run', message: '其他运行的失败' };
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device, other] });
    mocks.logs.mockResolvedValue({ entries: [old, warning] });
    render(<App />);
    await screen.findByTestId('queue-panel');

    const dismiss = vi.fn();
    mocks.toast.mockReturnValueOnce(dismiss);
    act(() => emit({ type: 'task_finished', device_id: 'd2', device_name: other.name, item: failed }));
    const options = mocks.toast.mock.lastCall?.[0];
    expect(options).toMatchObject({ type: 'error', body: expect.stringContaining('副设备') });
    expect(options.endContent.props.label).toBe('查看日志');
    act(() => options.endContent.props.onClick());

    expect(await screen.findByText(warning.message)).toBeInTheDocument();
    expect(screen.queryByText(old.message)).not.toBeInTheDocument();
    expect(mocks.logs).toHaveBeenCalledWith('d2', { limit: 20000, run_id: failed.run_id }, expect.any(AbortSignal));
    expect(dismiss).toHaveBeenCalledOnce();
  });

  it('shows initial loading and fetch failure, then supports retry', async () => {
    mocks.snapshot.mockRejectedValue(new Error('backend unavailable'));
    render(<App />);
    expect(await screen.findByText('正在读取设备和队列…')).toHaveAttribute('role', 'status');
    expect(await screen.findByText('backend unavailable')).toBeInTheDocument();
    mocks.snapshot.mockResolvedValue(empty);
    fireEvent.click(screen.getByRole('button', { name: '重新加载' }));
    await waitFor(() => expect(screen.queryByText('backend unavailable')).not.toBeInTheDocument());
  });

  it('switches the Astryx root theme and preserves missed schedule notifications', async () => {
    // Pre-mark guide dismissed so we inspect empty Home directly.
    localStorage.setItem(
      'yys-console-guide-progress',
      JSON.stringify({ completed: false, dismissed: true, currentStep: 0 }),
    );
    render(<App />);
    await screen.findByText('还没有连接模拟器');
    fireEvent.click(screen.getByRole('button', { name: '深色模式' }));
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    expect(localStorage.getItem('yys-console-theme')).toBe('dark');
    act(() =>
      emit({
        type: 'schedule_missed',
        kind: 'schedule',
        rule_id: 'r1',
        name: 'Daily',
        device_id: 'd1',
        missed_at: 'yesterday',
        reason: 'closed',
      }),
    );
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ type: 'error' }));
  });

  it('keeps a bounded sorted ring across overlapping replay batches', () => {
    const existing = Array.from({ length: 20000 }, (_, i) => entry(i + 1));
    const merged = mergeLogEntries(existing, [entry(19999), entry(20001), entry(20002)]);
    expect(merged).toHaveLength(20000);
    expect(merged[0].seq).toBe(3);
    expect(merged.at(-1)?.seq).toBe(20002);
    expect(new Set(merged.map((e) => e.seq)).size).toBe(20000);
    const appended = mergeLogEntries(merged, [entry(20003), entry(20004)]);
    expect(appended).toHaveLength(20000);
    expect(appended[0].seq).toBe(5);
    expect(appended.at(-1)?.seq).toBe(20004);
    expect(mergeLogEntries(appended, [entry(20004), entry(10000)])).toBe(appended);
  });
});
