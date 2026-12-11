import { useState, type ReactNode } from 'react';
import { LayerProvider } from '@astryxdesign/core/Layer';
import { Theme } from '@astryxdesign/core/theme';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { themes } from '../../astryx-themes.js';
import type { ChallengeOptionValue, Device, RosterAudit, TaskCatalogEntry } from '../api/types';
import { challengeValidationError, readChallengeOptions, TaskChallengeFields } from '../components/TaskChallengeFields';
import { AuditPanel } from '../views/AuditPanel';
import { DailyGoalsCard } from '../views/DailyGoalsCard';
import { DungeonRoiPanel } from '../views/DungeonRoiPanel';
import { OnboardingWizard } from '../views/OnboardingWizard';
import { PackSettings } from '../views/PackSettings';
import { TeamPresetSettings } from '../views/TeamPresetSettings';

const device: Device = {
  id: 'qa', name: '测试模拟器', serial: 'emulator-5554', adb_path: '', config_file: 'base.toml',
  enabled: true, safe_mode: true, identity: 'qa', queue_length: 0, pending_count: 0, next_schedule_at: '', last_error: '',
  worker: { device_id: 'qa', state: 'idle', last_error: '', current_item: null, has_screenshot: false, last_screenshot_at: '' },
  accounts: { second: { id: 'second', name: '副号', login_id: '', channel: '', server: '', role: '', config_file: 'second.toml' } },
};
const battleTask: TaskCatalogEntry = {
  key: 'personal', name: '个人突破', category: 'battle', scene: '结界突破', start_hint: '',
  enabled_by_default: true, takes_times: true, supports_team_preset: true,
};

function show(element: ReactNode) {
  return render(<Theme theme={themes.neutral} mode="light"><LayerProvider>{element}</LayerProvider></Theme>);
}

function mockApi(handler: (url: URL, init: RequestInit) => unknown) {
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    return Response.json(handler(new URL(path, window.location.origin), init));
  });
  vi.stubGlobal('fetch', fetcher);
  return fetcher;
}

const button = (name: string) => screen.getByRole('button', { name });
const setText = (name: string, value: string) => {
  fireEvent.change(screen.getByRole('textbox', { name }), { target: { value } });
};

async function select(user: ReturnType<typeof userEvent.setup>, field: string, option: string) {
  await user.click(screen.getByRole('combobox', { name: field }));
  await user.click(await screen.findByRole('option', { name: option }));
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

it('OnboardingWizard applies a profile only after preview and sends the preview revision', async () => {
  const user = userEvent.setup();
  const fetcher = mockApi((url, init) => {
    if (url.pathname === '/api/ui-config') return { guide_enabled: false };
    if (url.pathname === '/api/emulators') return { instances: [] };
    if (url.pathname === '/api/config/profiles') {
      return init.method === 'POST'
        ? { revision: 'reviewed-profile', plan: { name: '囤积日课' }, schedule: { time_hhmm: '07:30' } }
        : { profiles: [{ id: 'hoarder', name: '屯屯鼠' }] };
    }
    throw new Error('Unexpected API request ' + url.pathname);
  });
  show(<OnboardingWizard devices={[device]} selectedDevice={device} isPhone={false}
    onConnected={vi.fn()} onTrial={vi.fn()} />);
  act(() => { window.dispatchEvent(new Event('yys-open-guide')); });
  await user.click(button('下一步'));
  await user.click(button('下一步'));
  await user.click(await screen.findByRole('button', { name: '屯屯鼠' }));
  const profileWrites = () => fetcher.mock.calls
    .filter(([path, init]) => path === '/api/config/profiles' && init.method === 'POST')
    .map(([, init]) => JSON.parse(String(init.body)));
  const selected = { device_id: device.id, profile: 'hoarder' };
  expect(profileWrites()).toEqual([]);
  await user.click(button('预览画像设置'));
  expect(await screen.findByText('囤积日课 · 每日 07:30')).toBeInTheDocument();
  expect(profileWrites()).toEqual([{ ...selected, dry_run: true, confirmed: false }]);
  await user.click(button('确认套用画像'));
  expect(await screen.findByText('已套用玩家画像，推荐定时保持关闭')).toBeInTheDocument();
  expect(profileWrites()).toEqual([
    { ...selected, dry_run: true, confirmed: false },
    { ...selected, dry_run: false, confirmed: true, revision: 'reviewed-profile' },
  ]);
});

it('PackSettings installs the previewed bytes only after approving an untrusted fingerprint', async () => {
  const user = userEvent.setup();
  const file = new File(['archive bytes'], 'skin.yyspack');
  const pack = {
    id: 'test-skin', title: '测试庭院皮肤', version: '1.0', kind: 'skin', sha256: 'a'.repeat(64),
    trusted: false, fingerprint: 'test-fingerprint', signer: '', previous_version: '',
    files: { 'skin.json': 'sha' }, changes: [{ path: 'skin.json', state: 'added' }],
  };
  let installed = false;
  const fetcher = mockApi((url) => {
    if (url.pathname === '/api/packs') return { items: installed ? [pack] : [] };
    if (url.pathname === '/api/packs/preview') return pack;
    if (url.pathname === '/api/packs/install') { installed = true; return pack; }
    throw new Error('Unexpected API request ' + url.pathname);
  });
  show(<PackSettings isPhone={false} />);
  await user.upload(screen.getByLabelText('选择社区资源包'), file);
  const review = within(await screen.findByRole('dialog', { name: '资源包安装预览' }));
  expect(review.getByText('公钥指纹 · test-fingerprint')).toBeInTheDocument();
  const install = review.getByRole('button', { name: '确认安装资源包' });
  expect(install).toHaveAttribute('aria-disabled', 'true');
  const upload = { method: 'POST', body: file, headers: { 'Content-Type': 'application/octet-stream' } };
  expect(fetcher).toHaveBeenCalledWith('/api/packs/preview', expect.objectContaining(upload));
  expect(fetcher.mock.calls.some(([path]) => path.startsWith('/api/packs/install'))).toBe(false);
  await user.click(review.getByRole('checkbox', { name: '我已核对指纹，允许安装此资源包' }));
  await user.click(install);
  expect(await screen.findByText('已安装 测试庭院皮肤 1.0')).toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledWith('/api/packs/install?expected=' + pack.sha256 + '&allow_untrusted=true',
    expect.objectContaining(upload));
  expect(await screen.findByRole('link', { name: '下载 测试庭院皮肤 的 skin.json' })).toHaveAttribute(
    'href', '/api/packs/test-skin/assets/skin.json');
});

it('AuditPanel validates Beijing time and preserves applied filters across paging and export', async () => {
  const user = userEvent.setup();
  const fetcher = mockApi((url) => {
    expect(url.pathname).toBe('/api/audit');
    const offset = Number(url.searchParams.get('offset'));
    return {
      items: [{ id: String(offset), at: '2026-12-10T01:40:00Z', source: 'mcp', action: 'config.save',
        target: offset ? '第二页设备' : '第一页设备', status: 200 }],
      invalid: 0, next_offset: offset ? null : 30,
    };
  });
  const download = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  show(<AuditPanel />);
  expect(fetcher).not.toHaveBeenCalled();
  await user.click(button('查看审计'));
  expect(await screen.findByText(/第一页设备/)).toBeInTheDocument();
  setText('开始时间（北京时间）', '2026-02-30 09:30');
  expect(button('应用筛选')).toHaveAttribute('aria-disabled', 'true');
  expect(fetcher).toHaveBeenCalledTimes(1);
  setText('开始时间（北京时间）', '2026-12-10 09:30');
  setText('结束时间（北京时间）', '2026-12-10 10:30');
  setText('来源', ' mcp ');
  await user.click(button('应用筛选'));
  const filters = { limit: '30', source: 'mcp', since: '2026-12-10T01:30:00.000Z', until: '2026-12-10T02:30:00.000Z' };
  const params = (path: string) => Object.fromEntries(new URL(path, window.location.origin).searchParams);
  await waitFor(() => expect(params(fetcher.mock.lastCall![0])).toEqual({ ...filters, offset: '0' }));
  setText('来源', 'unapplied');
  await user.click(button('下一页'));
  expect(await screen.findByText(/第二页设备/)).toBeInTheDocument();
  expect(params(fetcher.mock.lastCall![0])).toEqual({ ...filters, offset: '30' });
  await user.click(button('导出当前页'));
  const link = download.mock.instances[0] as HTMLAnchorElement;
  expect(link.download).toBe('yys-audit.jsonl');
  expect(params(link.href)).toEqual({ ...filters, offset: '30', format: 'jsonl' });
});

it('DailyGoalsCard queues open goals for the displayed account and skips offering list edits to a regular user', async () => {
  const user = userEvent.setup();
  let queued = false;
  const fetcher = mockApi((url) => {
    if (url.pathname.endsWith('/catch-up')) queued = true;
    else expect(url.pathname).toBe('/api/stats/daily-goals');
    const report = {
      day: '2026-12-10', reset_at: '2026-12-10T22:00:00Z', configured: ['mail', 'guild_boss'], choices: [],
      goals: [
        { task: 'mail', name: '邮箱领奖', state: queued ? 'queued' : 'open', opens_at: '', closes_at: '' },
        { task: 'guild_boss', name: '狩猎战', state: 'waiting', opens_at: '2026-12-10T10:30:00Z', closes_at: '' },
      ],
    };
    return url.pathname.endsWith('/catch-up') ? { report, added: 1 } : report;
  });
  show(<DailyGoalsCard deviceId={device.id} accountId="second" />);
  await user.click(button('今日目标'));
  expect(await screen.findByText('开放时间 18:30')).toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledWith('/api/stats/daily-goals?device_id=qa&account_id=second', expect.anything());
  expect(screen.queryByRole('button', { name: '编辑清单' })).not.toBeInTheDocument();
  await user.click(button('补跑今日未完成'));
  expect(await screen.findByText('已加入 1 项任务。')).toBeInTheDocument();
  expect(screen.getByText('已排队')).toBeInTheDocument();
  expect(button('补跑今日未完成')).toHaveAttribute('aria-disabled', 'true');
  expect(fetcher).toHaveBeenCalledWith('/api/devices/qa/queue/catch-up?account_id=second',
    expect.objectContaining({ method: 'POST' }));
});

it('DungeonRoiPanel uses the selected account and observed stamina for a validated projection', async () => {
  const user = userEvent.setup();
  const fetcher = mockApi((url) => {
    if (url.pathname === '/api/stats/roi/projection') return {
      can_finish: false, rounds: 13, seconds_required: 780, seconds_remaining: 3600,
      stamina_required: 52, tickets_required: 0, seconds_per_round: 60, from_history: true, constraints: ['stamina'],
    };
    expect(url.pathname).toBe('/api/stats/roi');
    return {
      dungeons: [{ id: 'soul', name: '御魂', mean_seconds: 60, rounds_per_hour: 60, win_rate: 1,
        rounds: 4, curve: [], resources: [] }],
      last_stamina: { value: url.searchParams.get('account_id') === 'second' ? 35 : 70, at: '2026-12-10T10:30:00Z' },
    };
  });
  show(<DungeonRoiPanel deviceId={device.id} days={30} refresh={0} accounts={device.accounts} />);
  await user.click(button('副本收益与达标预测'));
  expect(await screen.findByRole('heading', { name: '御魂' })).toBeInTheDocument();
  await select(user, '统计账号', '副号');
  expect(await screen.findByRole('textbox', { name: '可用体力' })).toHaveValue('35');
  expect(fetcher).toHaveBeenCalledWith('/api/stats/roi?device_id=qa&days=30&account_id=second', expect.anything());
  await user.click(button('计算达标预测'));
  expect(screen.getByText('请填写进度、资源和北京时间截止时间。')).toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => path.includes('/projection'))).toBe(false);
  await select(user, '单场用时来源', '御魂');
  setText('目标进度', '100');
  setText('每场进度', '8');
  setText('每场体力', '4');
  setText('截止时间（北京时间）', '2026-12-10 21:30');
  await user.click(button('计算达标预测'));
  expect(await screen.findByText('体力不足')).toBeInTheDocument();
  expect(screen.getByText('还需 13 场 · 体力 52 · 门票 0')).toBeInTheDocument();
  const query = new URL(fetcher.mock.lastCall![0], window.location.origin).searchParams;
  expect(Object.fromEntries(query)).toMatchObject({
    device_id: 'qa', account_id: 'second', dungeon: 'soul', activity: 'scroll', goal: '100',
    stamina: '35', stamina_per_round: '4', points_per_round: '8', deadline: '2026-12-10T21:30:00+08:00',
  });
});

it('TeamPresetSettings fetches the account audit and delegates individual draft resets', async () => {
  const user = userEvent.setup();
  const roster = { updated_at: '2026-12-10T10:30:00Z', groups: [{ name: '日常', teams: ['突破队'] }] };
  const audit: RosterAudit = {
    updated_at: roster.updated_at, errors: 1, warnings: 0,
    rows: [{ task: battleTask.key, origin: 'plan', source: '日课', reference: '旧分组/旧队伍',
      level: 'error', updated_at: roster.updated_at,
      issues: [{ code: 'not_found', level: 'error', message: '目录中找不到该队伍' }] }],
  };
  const fetcher = mockApi(url => {
    if (url.pathname.endsWith('/roster-audit')) return audit;
    if (url.pathname.endsWith('/roster-presets')) return roster;
    throw new Error('Unexpected API request ' + url.pathname);
  });
  const change = vi.fn();
  const reset = vi.fn();
  const sync = vi.fn();
  show(<TeamPresetSettings device={device} accountId="second" tasks={[battleTask]}
    settings={{ personal: { preset_enabled: true, preset: '日常/突破队' } }} drafts={{ personal: '1-2' }}
    isPhone={false} disabled={false} canSync={false} rosterSyncBusy={false}
    onChange={change} onResetTask={reset} onRunRosterSync={sync} />);
  expect(await screen.findByText('阵容体检发现 1 条异常引用')).toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledWith('/api/devices/qa/roster-audit?account_id=second', expect.anything());
  expect(fetcher).toHaveBeenCalledWith('/api/devices/qa/roster-presets?account_id=second', expect.anything());
  await user.click(button('查看详情'));
  expect(screen.getByText('目录中找不到该队伍')).toBeInTheDocument();
  expect(button('同步游戏队伍预设')).toHaveAttribute('aria-disabled', 'true');
  const row = within(screen.getByTestId('team-preset-row-personal'));
  await user.click(row.getByRole('button', { name: /个人突破/ }));
  await user.click(row.getByRole('button', { name: '恢复沿用当前阵容' }));
  expect(change).toHaveBeenCalledWith('personal', false);
  await user.click(row.getByRole('button', { name: '撤销此项' }));
  expect(reset).toHaveBeenCalledWith('personal');
  expect(sync).not.toHaveBeenCalled();
});

it('TaskChallengeFields validates a conditional integer override and clears it on inheritance', async () => {
  const user = userEvent.setup();
  const task: TaskCatalogEntry = {
    ...battleTask, key: 'qiling', name: '契灵', supports_team_preset: false,
    challenge_options: {
      target_policy: { label: '目标处理方式（单人）', values: ['search', 'existing_only'],
        value_labels: { search: '未出现时探查', existing_only: '仅结契已有目标' } },
      search_attack_limit: { kind: 'number', label: '探查上限', min_value: 0, max_value: 999999, unit: '场',
        visible_when: { all_of: [{ field: 'mode', equals: 'single' }, { field: 'target_policy', equals: 'search' }] } },
    },
  };
  const defaults = { mode: 'single', target_policy: 'existing_only' };
  const change = vi.fn<(options: Record<string, ChallengeOptionValue>) => void>();
  function Editor() {
    const [options, setOptions] = useState<Record<string, ChallengeOptionValue>>({});
    return <TaskChallengeFields task={task} defaults={defaults} options={options} isPhone={false}
      onChange={(next) => { setOptions(next); change(next); }} />;
  }
  show(<Editor />);
  expect(screen.queryByRole('textbox', { name: '探查上限' })).not.toBeInTheDocument();
  await select(user, '目标处理方式（单人）', '未出现时探查');
  setText('探查上限', '1.5');
  const lastOptions = () => change.mock.lastCall![0];
  expect(challengeValidationError(task, lastOptions(), true, defaults)).toContain('0～999999 场的整数');
  expect(readChallengeOptions(task, lastOptions(), defaults)).toEqual({ target_policy: 'search' });
  setText('探查上限', '0');
  expect(lastOptions()).toEqual({ target_policy: 'search', search_attack_limit: 0 });
  expect(challengeValidationError(task, lastOptions(), true, defaults)).toBe('');
  await select(user, '目标处理方式（单人）', '按设备配置 · 仅结契已有目标');
  expect(screen.queryByRole('textbox', { name: '探查上限' })).not.toBeInTheDocument();
  expect(lastOptions()).toEqual({});
});
