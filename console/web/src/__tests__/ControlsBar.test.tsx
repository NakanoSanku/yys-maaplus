import { fireEvent, render, screen, within } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { Device, WorkerState } from '../api/types';
import { ControlsBar, CurrentTaskProgress } from '../components/ControlsBar';

function makeDevice(state: WorkerState, completed = 0, times: number | null = 10, safeMode = false): Device {
  return {
    id: 'dev1',
    name: '测试设备',
    serial: '127.0.0.1:16384',
    adb_path: 'adb',
    config_file: 'config.toml',
    enabled: true,
    safe_mode: safeMode,
    identity: 'emulator-5554',
    last_error: '',
    queue_length: 1,
    pending_count: state === 'idle' || state === 'error' ? 1 : 0,
    next_schedule_at: '',
    worker: {
      device_id: 'dev1',
      state,
      last_error: '',
      has_screenshot: false,
      last_screenshot_at: '',
      current_item:
        state === 'idle'
          ? null
          : {
              id: 'item1',
              task: 'solo',
              task_name: '单人副本',
              times,
              progress_target: times,
              options: {},
              status: state === 'paused' ? 'paused' : 'running',
              completed,
              result: null,
              error: '',
              report_path: '',
              created_at: '',
              started_at: '',
              finished_at: '',
              schedule_id: '',
            },
    },
  };
}

function renderBar(state: WorkerState, completed = 0, times: number | null = 10, safeMode = false) {
  const onStart = vi.fn();
  const onPause = vi.fn();
  const onResume = vi.fn();
  const onStop = vi.fn();
  const onSkip = vi.fn();
  const onToggleSafeMode = vi.fn();
  const device = makeDevice(state, completed, times, safeMode);
  const view = render(
    <Theme theme={themes[defaultThemeSlug]} mode="light">
      <ControlsBar
        device={device}
        snapshot={device.worker}
        onStart={onStart}
        onPause={onPause}
        onResume={onResume}
        onStop={onStop}
        onSkip={onSkip}
        onToggleSafeMode={onToggleSafeMode}
      />
    </Theme>,
  );
  return { ...view, onStart, onPause, onResume, onStop, onSkip, onToggleSafeMode };
}

describe('ControlsBar', () => {
  it.each([
    [2, '2 / 2 次'],
    [null, '已完成 2 次'],
    [0, '已完成 2 次'],
  ] as const)('shows the effective task target %s with an explicit request of nine', (target, expected) => {
    const snapshot = makeDevice('running', 2, 9).worker;
    snapshot.current_item!.progress_target = target;
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><CurrentTaskProgress snapshot={snapshot} /></Theme>);
    expect(screen.getByText(expected, { exact: false })).toBeInTheDocument();
    expect(screen.queryByText('2 / 9 次')).not.toBeInTheDocument();
  });
  it.each(['running', 'starting', 'error'] as const)('matches the primary action to %s', (state) => {
    const handlers = renderBar(state);
    const label = state === 'running' ? '暂停' : state === 'starting' ? '启动中…' : '开始';
    const primary = screen.getByRole('button', { name: label });
    fireEvent.click(primary);
    if (state === 'running') expect(handlers.onPause).toHaveBeenCalledOnce();
    if (state === 'error') expect(handlers.onStart).toHaveBeenCalledOnce();
    if (state === 'starting') {
      expect(primary).toHaveAttribute('aria-disabled', 'true');
      expect(handlers.onStart).not.toHaveBeenCalled();
    }
  });

  it('keeps the paused task and its exact run logs in the phone controls', () => {
    const device = makeDevice('paused', 3, 12, true);
    device.worker.current_item!.run_id = 'current-run';
    device.last_error = '上一项失败';
    device.last_error_run_id = 'previous-run';
    device.last_error_task = '领取邮箱';
    const onOpenLogs = vi.fn();
    const onResume = vi.fn();
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <ControlsBar isPhone device={device} snapshot={device.worker} onOpenLogs={onOpenLogs}
        onStart={vi.fn()} onPause={vi.fn()} onResume={onResume} onStop={vi.fn()} onSkip={vi.fn()} />
    </Theme>);

    const controls = within(screen.getByTestId('controls-bar'));
    expect(controls.getByText('单人副本')).toBeInTheDocument();
    expect(controls.getByText('已暂停')).toBeInTheDocument();
    expect(controls.getByText('安全试运行')).toBeInTheDocument();
    expect(controls.getByRole('progressbar')).toHaveAttribute('aria-valuetext', '3 / 12 次');
    fireEvent.click(controls.getByRole('button', { name: '任务日志' }));
    expect(onOpenLogs).toHaveBeenNthCalledWith(1, '单人副本', false, 'current-run');
    fireEvent.click(controls.getByRole('button', { name: '继续' }));
    expect(onResume).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole('button', { name: '查看故障日志' }));
    expect(onOpenLogs).toHaveBeenNthCalledWith(2, '领取邮箱', true, 'previous-run');
  });

  it('shows single Start button in idle state without duplicate pause/resume clutter', () => {
    const { onStart } = renderBar('idle', 0, 10, true);
    expect(screen.getByText('空闲')).toBeInTheDocument();
    expect(screen.getAllByText('安全试运行').length).toBeGreaterThan(0);

    const startBtn = screen.getByRole('button', { name: '开始' });
    expect(startBtn).not.toHaveAttribute('aria-disabled', 'true');
    expect(screen.queryByRole('button', { name: '暂停' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '继续' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: '停止' })).toHaveAttribute('aria-disabled', 'true');

    fireEvent.click(startBtn);
    expect(onStart).toHaveBeenCalledTimes(1);
  });

  it('leaves Start disabled when the queue has no next task', () => {
    const device = makeDevice('idle');
    const onStart = vi.fn();
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <ControlsBar device={device} snapshot={device.worker} nextItem={null}
        onStart={onStart} onPause={vi.fn()} onResume={vi.fn()} onStop={vi.fn()} onSkip={vi.fn()} />
    </Theme>);
    const start = screen.getByRole('button', { name: '开始' });
    expect(start).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(start);
    expect(onStart).not.toHaveBeenCalled();
  });

  it('opens device-level faults without assigning them to a previous task', () => {
    const device = makeDevice('error');
    device.last_error = '之前的任务失败';
    device.last_error_run_id = 'previous-run';
    device.last_error_task = '单人副本';
    device.worker.current_item = null;
    device.worker.last_error = '无法连接模拟器';
    const openLogs = vi.fn();
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <ControlsBar device={device} snapshot={device.worker} isPhone onOpenLogs={openLogs}
        onStart={vi.fn()} onPause={vi.fn()} onResume={vi.fn()} onStop={vi.fn()} onSkip={vi.fn()} />
    </Theme>);
    expect(screen.getByText('无法连接模拟器')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '查看故障日志' }));
    expect(openLogs).toHaveBeenCalledExactlyOnceWith('', true, undefined);
  });

  it('shows plain pausing copy without tick jargon and keeps Stop enabled', () => {
    renderBar('pausing', 3, 10);
    expect(screen.getByText('暂停中')).toBeInTheDocument();
    expect(screen.queryByText(/tick/i)).not.toBeInTheDocument();
    expect(screen.getByText('3 / 10 次')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '暂停中…' })).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByRole('button', { name: '停止' })).not.toHaveAttribute('aria-disabled', 'true');
  });

  it('shows Resume in paused state and Skip inside overflow menu', async () => {
    const { onResume, onSkip } = renderBar('paused', 4, 10);
    expect(screen.getByText('已暂停')).toBeInTheDocument();

    const resumeBtn = screen.getByRole('button', { name: '继续' });
    expect(resumeBtn).not.toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(resumeBtn);
    expect(onResume).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: '更多控制' }));
    const skipItem = await screen.findByText('跳过当前任务');
    fireEvent.click(skipItem);
    expect(onSkip).toHaveBeenCalledTimes(1);
  });

  it('disables controls in stopping state', () => {
    renderBar('stopping', 5, 10);
    expect(screen.getByText('停止中')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '停止中…' })).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByRole('button', { name: '停止' })).toHaveAttribute('aria-disabled', 'true');
  });
  it.each(['idle', 'running', 'paused', 'starting', 'pausing', 'stopping', 'error'] as const)(
    'phone primary label/action matches %s', (state) => {
      const device = makeDevice(state), start = vi.fn(), pause = vi.fn(), resume = vi.fn();
      render(<Theme theme={themes[defaultThemeSlug]} mode="light"><ControlsBar device={device}
        snapshot={device.worker} isPhone onStart={start} onPause={pause} onResume={resume}
        onStop={vi.fn()} onSkip={vi.fn()} onToggleSafeMode={vi.fn()} /></Theme>);
      const labels = { idle: '开始', running: '暂停', paused: '继续', starting: '启动中…', pausing: '暂停中…', stopping: '停止中…', error: '开始' };
      const primary = screen.getByRole('button', { name: labels[state] });
      fireEvent.click(primary);
      expect(start).toHaveBeenCalledTimes(state === 'idle' || state === 'error' ? 1 : 0);
      expect(pause).toHaveBeenCalledTimes(state === 'running' ? 1 : 0);
      expect(resume).toHaveBeenCalledTimes(state === 'paused' ? 1 : 0);
      expect(screen.queryByRole('button', { name: '停止' })).not.toBeInTheDocument();
    });

});
