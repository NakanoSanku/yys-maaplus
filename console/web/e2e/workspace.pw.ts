import { expect, test } from '@playwright/test';
import { readFileSync } from 'node:fs';
import type { ConsoleSnapshot } from '../src/api/types';

const task = {
  key: 'mail', name: '一键领取邮箱奖励', scene: '邮箱', start_hint: '庭院', enabled_by_default: true,
  supports_cut_in: true, takes_times: false, category: 'routine' as const,
};
const snapshot: ConsoleSnapshot = {
  server_boot_id: 'e2e-only', tasks: [task], presets: [], schedules: { rules: [], missed: [] },
  queues: { e2e: [] }, devices: [{
    id: 'e2e', name: '离线验收设备', serial: '127.0.0.1:15999', adb_path: 'adb', config_file: 'config.toml',
    enabled: true, safe_mode: true, identity: 'e2e-only', last_error: '', queue_length: 0, pending_count: 0,
    next_schedule_at: '', worker: {
      device_id: 'e2e', state: 'idle', last_error: '', current_item: null, has_screenshot: false,
      last_screenshot_at: '',
    },
  }],
};

test.beforeEach(async ({ page }, testInfo) => {
  const dark = testInfo.project.name === 'desktop-dark';
  const workspace: ConsoleSnapshot = testInfo.title.includes('starts a squad') ? { ...snapshot, devices: [0, 1].map((number) => {
    const id = `device-${number}`;
    return { ...snapshot.devices[0], id, name: `验收模拟器${number + 1}`, safe_mode: false,
      worker: { ...snapshot.devices[0].worker, device_id: id }, accounts: { main: { id: 'main',
        name: `验收角色${number + 1}`, channel: '测试渠道', login_id: `offline-${number}`, server: '离线',
        role: `测试角色${number + 1}`, config_file: `profile-${number}.toml` } } };
  }) } : snapshot;
  await page.addInitScript((theme) => localStorage.setItem('yys.console.theme.v1', theme), dark ? 'dark' : 'light');
  await page.routeWebSocket('**/api/ws*', (ws) => ws.send(JSON.stringify({ type: 'snapshot', ...workspace })));
  await page.route('**/api/**', async (route) => {
    const { pathname, searchParams } = new URL(route.request().url());
    if (pathname === '/api/backup/export') {
      await route.fulfill({ body: '只用于离线界面测试', contentType: 'application/octet-stream',
        headers: { 'Content-Disposition': 'attachment; filename="yys-maaplus-backup-20261209.yysbak"' } });
      return;
    }
    if (pathname === '/api/backup/cloud') {
      const current = { enabled: false, provider: 'webdav', url: '', allow_private: false, bucket: '',
        key: 'yys-maaplus.yysbak', region: 'us-east-1', interval_minutes: 360, revision: '' };
      const change = route.request().method() === 'PUT' ? route.request().postDataJSON() : {};
      const { archive_password: secret, ...visible } = change;
      await route.fulfill({ json: { ...current, ...visible, has_archive_password: Boolean(secret) } });
      return;
    }
    if (pathname === '/api/emulators/power') {
      await route.fulfill({ json: route.request().method() === 'PUT' ? route.request().postDataJSON() : {
        enabled: false, idle_seconds: 900, action: 'limit_fps', idle_fps: 15, restart_on_daemon_hang: false,
        auto_mute_on_start: false, restart_on_frozen: false,
      } });
      return;
    }
    const cleanup = { images_days: 7, run_days: 30, runs_max_bytes: 100_000_000, native_keep: 20, native_days: 7, protect_hours: 24 };
    const replies: Record<string, unknown> = {
      '/api/auth/status': { lan: false, remote: false, paired: true, can_admin: true },
      '/api/snapshot': workspace,
      '/api/devices': { devices: workspace.devices },
      '/api/devices/e2e/queue': { items: [] },
      '/api/devices/e2e/logs': { entries: [] },
      '/api/devices/e2e/task-defaults': { defaults: {} },
      '/api/presets': { presets: [] },
      '/api/schedules': snapshot.schedules,
      '/api/ui-config': { favorite_tasks: [], tips_enabled: false },
      '/api/history': { items: [], total: 0, limit: 50, offset: 0 },
      '/api/devices/e2e/history': { items: [], total: 0, limit: 50, offset: 0 },
      '/api/version': { current: '0.1.0', latest: searchParams.has('check') ? '0.2.0' : '',
        update_available: searchParams.has('check'), releases_url: 'https://github.com/NakanoSanku/yys-maaplus/releases' },
      '/api/maintenance': { enabled: false, policy: cleanup, defaults: cleanup, last_result: null, running: false, usage: {} },
      '/api/squads/launch': { id: 'offline-squad', state: 'joining', members: [] },
      '/api/emulators/windows': { windows: 2, sessions: 2 },
      '/api/emulators': { instances: [] },
    };
    await route.fulfill(pathname in replies ? { json: replies[pathname] }
      : { status: 404, json: { detail: '离线验收接口' } });
  });
});

test('opens the main pages and returns to the selected device', async ({ page }, testInfo) => {
  await page.goto('/');
  const nav = page.getByRole('navigation', { name: '主导航' });
  await expect(nav.getByText('挂机', { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('home.png'), animations: 'disabled' });

  for (const [label, key] of [['任务方案', 'plans'], ['定时', 'schedules'], ['执行记录', 'history'], ['设置', 'settings']]) {
    await nav.getByText(label, { exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`page=${key}`));
  }
  await nav.getByText('挂机', { exact: true }).click();
  await expect(page).not.toHaveURL(/page=settings/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
});

test('edits the soul capacity threshold and reads its daily warning', async ({ page }, testInfo) => {
  const config = {
    path: 'config.toml', exists: true, raw_toml: '', validation_error: '',
    settings: { guards: { on_no_stamina: 'stop', auto_cleanup_on_soul_full: false,
      auto_preemptive_soul_cleanup: false, soul_cleanup_threshold_ratio: 0.92, bounty_trusted_friends: [] },
    soul_cleanup: { batch_mode: 'native', mode: 'offer', dry_run: false, native_filters: ['1星', '0-2'], native_scheme: '' } },
  };
  const saves: Array<{ confirmed?: boolean; patch: { guards: {
    soul_cleanup_threshold_ratio?: number; auto_preemptive_soul_cleanup?: boolean;
  } } }> = [];
  await page.route('**/api/config**', async (route) => {
    if (route.request().method() === 'GET') return route.fulfill({ json: config });
    const payload = route.request().postDataJSON();
    saves.push(payload);
    if (payload.patch.guards.auto_preemptive_soul_cleanup && !payload.confirmed) {
      await route.fulfill({ json: { saved: false, requires_confirmation: true, path: config.path, warnings: [{
        key: 'guards.auto_preemptive_soul_cleanup', label: '库容预防性整理', old_value: false, new_value: true,
        reason: '此配置允许使用资源，需确认后生效。',
      }] } });
      return;
    }
    config.settings.guards = { ...config.settings.guards, ...payload.patch.guards };
    await route.fulfill({ json: { ...config, saved: true, warnings: [], backup_path: '', settings: {
      ...config.settings,
    } } });
  });
  await page.route('**/api/stats/daily-digest**', (route) => route.fulfill({ json: {
    day: '2026-12-09', wins: 12, losses: 0, seconds: 900, resources: {}, tasks: {}, purchases: {}, foster_cards: {}, errors: {},
    soul_capacity: { current: 6500, maximum: 7000, estimated: 6500, projected: 6500, threshold: 0.92, warning: '御魂即将爆仓' },
  } }));
  await page.route('**/daily-goals**', (route) => route.fulfill({ json: { goals: [], choices: [], configured: [] } }));
  await page.route('**/api/devices/e2e/journals/pending**', (route) => route.fulfill({ json: { items: [
    { journal: 'soul_cleanup', entry: '奉纳', revision: 'preview-a',
      details: { count: 1, inventory_before: '6500/7000', candidates: ['第1行第1格 · 5星 +0'] } },
    { journal: 'courtyard_sweep', entry: '永久勾玉卡', revision: 'preview-b',
      details: { reward: '永久勾玉卡', amount: 5 } },
  ] } }));
  await page.goto('/');
  const nav = page.getByRole('navigation', { name: '主导航' });
  await nav.getByText('设置', { exact: true }).click();
  await page.getByText('任务配置', { exact: true }).first().click();
  const threshold = page.getByLabel('御魂库容预警阈值');
  await threshold.scrollIntoViewIfNeeded();
  await expect(page.getByLabel('达到预警时在任务间隙整理')).not.toBeChecked();
  await expect(threshold).toHaveValue('92');
  await threshold.press('Control+a');
  await threshold.pressSequentially('95.5');
  await threshold.press('Tab');
  await page.screenshot({ path: testInfo.outputPath('soul-capacity-settings.png'), animations: 'disabled' });
  await page.getByRole('button', { name: '保存偏好' }).click();
  await expect.poll(() => saves.at(-1)?.patch.guards.soul_cleanup_threshold_ratio).toBe(0.955);
  await page.getByLabel('达到预警时在任务间隙整理').check();
  await page.getByRole('button', { name: '保存偏好' }).click();
  const dialog = page.getByRole('alertdialog', { name: '确认自动操作开关' });
  await expect(dialog).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('soul-capacity-approval.png'), animations: 'disabled' });
  await dialog.getByRole('button', { name: '确认保存' }).click();
  await expect.poll(() => saves.at(-1)?.confirmed).toBe(true);
  await nav.getByText('执行记录', { exact: true }).click();
  await page.getByRole('tab', { name: '每日战报' }).click();
  await expect(page.getByText('御魂即将爆仓')).toBeVisible();
  await expect(page.getByText('上次实测 6500/7000 · 预计 6500/7000')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
  await page.screenshot({ path: testInfo.outputPath('soul-capacity-warning.png'), animations: 'disabled' });
  await nav.getByText('挂机', { exact: true }).click();
  await page.getByRole('button', { name: '核对消费账本' }).click();
  const pending = page.getByRole('dialog', { name: '待核对消费账本' });
  await expect(pending.getByText('御魂整理 · 设备默认账号')).toBeVisible();
  await expect(pending.getByText('庭院免费奖励 · 设备默认账号')).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('soul-capacity-pending.png'), animations: 'disabled' });
});

test('installs a guild calendar with a daytime kirin start', async ({ page }, testInfo) => {
  const submissions: Array<{ kirin_at: string; apply: boolean }> = [];
  await page.route('**/api/schedules/guild-week', async (route) => {
    const body = route.request().postDataJSON();
    submissions.push({ kirin_at: body.kirin_at, apply: body.apply });
    const everyDay = [0, 1, 2, 3, 4, 5, 6];
    const rules = [
      { id: 'kirin', name: '鬼王麒麟', time_hhmm: body.kirin_at, weekdays: [0, 1, 2, 3], window_end_hhmm: '23:00' },
      { id: 'yinjie', name: '阴界之门', time_hhmm: '19:00', weekdays: [4, 5, 6] },
      { id: 'guild_boss', name: '首领退治', time_hhmm: body.boss_at, weekdays: [5] },
      { id: 'guild_feast', name: '寮宴会', time_hhmm: body.feast_at, weekdays: body.feast_weekdays },
      { id: 'guild', name: '寮突破', time_hhmm: body.raid_at, weekdays: everyDay },
      { id: 'guild_daily', name: '寮祈愿及捐献', time_hhmm: body.daily_at, weekdays: everyDay },
    ];
    await route.fulfill({ json: { applied: body.apply, rules } });
  });

  await page.goto('/');
  await page.getByRole('navigation', { name: '主导航' }).getByText('定时', { exact: true }).click();
  await page.getByRole('button', { name: '安装北京时间寮周历' }).click();
  const dialog = page.getByRole('dialog', { name: '安装北京时间寮周历' });
  const time = dialog.getByLabel('鬼王麒麟', { exact: true });
  const preview = dialog.getByRole('button', { name: '检查时段冲突' });
  if (await time.getAttribute('type') !== 'time') {
    await time.fill('05:59');
    await time.press('Tab');
    await expect(preview).toBeDisabled();
    await expect(dialog.getByText('请选择 06:00 至 22:59 的时间。').first()).toBeVisible();
  }
  await time.fill('10:30');
  await time.press('Tab');
  await preview.click();
  await expect(dialog.getByText('鬼王麒麟 · 周一、周二、周三、周四 10:30')).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('guild-week-preview.png'), animations: 'disabled' });
  if (testInfo.project.name === 'phone') {
    await dialog.getByText(/^寮祈愿及捐献 · /).scrollIntoViewIfNeeded();
    await page.screenshot({ path: testInfo.outputPath('guild-week-scrolled.png'), animations: 'disabled' });
  }
  await dialog.getByRole('button', { name: '确认安装周历' }).click();
  await expect(dialog).toBeHidden();
  expect(submissions).toEqual([{ kirin_at: '10:30', apply: false }, { kirin_at: '10:30', apply: true }]);
});

test('records a settled frame and downloads the fixture archive', async ({ page }, testInfo) => {
  const fixture = readFileSync(new URL('../../../tests/fixtures/live/courtyard/20261112T151027_589417.png', import.meta.url));
  const requests: Array<Record<string, unknown>> = [];
  let stamp = 0;
  const session = { id: 'offline-recorder', steps: [], repository_export: true };
  await page.route(/\/api\/devices\/e2e\/screenshot(?:\/capture|\?|$)/, async (route) => {
    if (route.request().method() === 'POST') {
      await route.fulfill({ json: { captured: true, captured_at: String(++stamp) } });
    } else {
      await route.fulfill({ body: fixture, contentType: 'image/png' });
    }
  });
  await page.route(/\/api\/devices\/e2e\/recordings(?:\/.*)?$/, async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/steps')) {
      requests.push(route.request().postDataJSON());
      await route.fulfill({ json: { ...session, steps: [{ role: 'title', point: [600, 340],
        box: [555, 295, 134, 60], roi: [505, 265, 220, 114] }] } });
    } else if (url.pathname.endsWith('/export')) {
      requests.push(route.request().postDataJSON());
      await route.fulfill({ json: { scene: 'offline_draft', frames: 2, path: 'tests/fixtures/drafts/offline_draft' } });
    } else if (url.pathname.endsWith('/exports/offline_draft')) {
      await route.fulfill({ body: 'offline archive', contentType: 'application/zip',
        headers: { 'Content-Disposition': 'attachment; filename="offline_draft.zip"' } });
    } else {
      await route.fulfill({ json: session });
    }
  });

  await page.goto('/');
  await page.getByRole('navigation', { name: '主导航' }).getByText('设置', { exact: true }).click();
  await page.getByRole('button', { name: '识别标定与活动包', exact: false }).click();
  await page.getByRole('button', { name: '实况录制器' }).click();
  const recorder = page.getByRole('dialog', { name: '实况录制器' });
  await recorder.getByRole('switch', { name: '向游戏发送实际点击' }).click();
  const delay = recorder.getByLabel('点击后等待', { exact: true });
  await delay.fill('2100');
  await delay.press('Tab');
  const frame = recorder.getByRole('img', { name: '录制实况画面' });
  await frame.click();
  expect(requests).toHaveLength(0);
  const confirm = page.getByRole('alertdialog', {name:'确认实机点击？'});
  await confirm.getByRole('button', {name:'确认并点击'}).click();
  await expect(recorder.getByText('已记录第 1 步')).toBeVisible();
  expect(requests[0]).toMatchObject({ send_input: true, confirm_input: true, settle_ms: 2100 });

  await recorder.getByLabel('草稿编号', { exact: true }).fill('offline_draft');
  await recorder.getByRole('combobox', { name: '回归样本目录' }).click();
  await page.getByRole('option', { name: '仓库样本草稿目录' }).click();
  await recorder.getByRole('button', { name: '导出回归样本' }).click();
  await expect(recorder.getByText('已导出 2 帧至 tests/fixtures/drafts/offline_draft')).toBeVisible();
  expect(requests[1]).toEqual({ kind: 'fixture', name: 'offline_draft', target: 'repository' });
  const download = recorder.getByRole('link', { name: '下载样本 ZIP' });
  await download.scrollIntoViewIfNeeded();
  await page.screenshot({ path: testInfo.outputPath('recording-export.png'), animations: 'disabled' });
  const pendingDownload = page.waitForEvent('download');
  await download.click();
  expect((await pendingDownload).suggestedFilename()).toBe('offline_draft.zip');
});

test('shows a yellow rendering stability warning after two blackouts', async ({ page }, testInfo) => {
  await page.route('**/api/emulators', async (route) => route.fulfill({ json: { instances: [{
    vendor: 'mumu', index: 0, running: true, name: 'MuMu 15 验收实例', address: snapshot.devices[0].serial,
  }] } }));
  await page.route('**/api/devices/e2e/diagnostics', async (route) => route.fulfill({ json: {
    pid: 1900, cpu_percent: 4.5, memory_bytes: 1200 * 1048576, ipc_latency_ms: 8,
    extras: ['mumu'], display: { healthy: true, detail: '1280 × 720 · 240 dpi' },
    graphics: { engine: 'Vulkan', fps_limit: 60, memory_mib: 6144 },
    rendering: { available: true, blackouts_7d: 2, frozen_runs_7d: 1, recovered_7d: 2, recovery_rate: 2 / 3,
      incidents_24h: 2, warning: true,
      suggestion: '在 MuMu 的性能设置中可试用 DirectX 兼容模式。请核对宿主显卡驱动，以及模拟器是否选用了高性能显卡。' },
  } }));

  await page.goto('/');
  await page.getByRole('navigation', { name: '主导航' }).getByText('设置', { exact: true }).click();
  if (testInfo.project.name === 'phone') await page.getByRole('button', { name: '模拟器', exact: true }).click();
  await page.getByRole('button', { name: /查看实例|刷新实例状态/ }).click();
  await page.getByRole('button', { name: '设备诊断' }).click();
  await expect(page.getByText('渲染后端 Vulkan · 帧率上限 60 FPS · 分配内存 6144 MiB')).toBeVisible();
  await expect(page.getByText(/已确认恢复 2 次（67%）/)).toBeVisible();
  const warning = page.getByText('近 24 小时黑屏或冻屏 2 次', { exact: true });
  await expect(warning).toBeVisible();
  await warning.evaluate(element => element.scrollIntoView({ block: 'center' }));
  const bounds = await warning.boundingBox();
  expect(bounds!.y + bounds!.height).toBeLessThan(page.viewportSize()!.height - 64);
  await page.screenshot({ path: testInfo.outputPath('rendering-warning.png'), animations: 'disabled' });
});

test('filters management audit and downloads the current page', async ({ page }, testInfo) => {
  const row = { id: 'audit-fixture', at: '2026-12-09T11:48:00+00:00', source: 'loopback',
    action: 'queue.clear', target: 'e2e', status: 200 };
  await page.route('**/api/audit?*', async (route) => {
    const query = new URL(route.request().url()).searchParams;
    if (query.get('format') === 'jsonl') {
      await route.fulfill({
        body: JSON.stringify(row) + '\n', contentType: 'application/x-ndjson',
        headers: { 'Content-Disposition': 'attachment; filename="yys-audit.jsonl"' },
      });
      return;
    }
    const items = query.get('source') === 'loopback' && query.has('since') ? [row] : [];
    await route.fulfill({ json: { items, next_offset: null, invalid: 0 } });
  });
  await page.goto('/');
  await page.getByRole('navigation', { name: '主导航' }).getByText('设置', { exact: true }).click();
  await page.getByRole('button', { name: '存储与反馈', exact: false }).click();
  await page.getByRole('button', { name: '查看审计', exact: true }).click();
  const modal = page.getByRole('dialog', { name: '管理审计' });
  await expect(modal.getByText('没有符合筛选条件的操作。')).toBeVisible();
  await modal.getByLabel('来源').fill('loopback');
  await modal.getByLabel('动作').fill('queue.clear');
  await modal.getByLabel('开始时间（北京时间）').fill('2026-12-09 00:00');
  await modal.getByRole('button', { name: '应用筛选' }).click();
  await expect(modal.getByText('清空队列')).toBeVisible();
  await modal.getByRole('button', { name: '导出当前页' }).scrollIntoViewIfNeeded();
  await page.screenshot({ path: testInfo.outputPath('management-audit.png'), animations: 'disabled' });
  const download = page.waitForEvent('download');
  await modal.getByRole('button', { name: '导出当前页' }).click();
  expect((await download).suggestedFilename()).toBe('yys-audit.jsonl');
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
});

test('checks daily goals and queues only the remaining open goal', async ({ page }, testInfo) => {
  const complete = { task: 'mail', name: '领取邮箱奖励', state: 'done', opens_at: '', closes_at: '' };
  const remaining = { task: 'agency', name: '庭院事务', state: 'open', opens_at: '', closes_at: '' };
  const future = { task: 'demon_encounter', name: '逢魔之时', state: 'waiting',
    opens_at: '2026-12-09T17:00:00+08:00', closes_at: '2026-12-09T22:00:00+08:00' };
  let goals = [complete, remaining, future];
  let configured = goals.map((row) => row.task);
  const report = () => ({ day: '2026-12-09', reset_at: '2026-12-10T06:00:00+08:00',
    configured, goals, choices: [complete, remaining, future] });
  await page.route('**/api/stats/daily-goals?*', async (route) => {
    if (route.request().method() === 'PUT') configured = route.request().postDataJSON().tasks;
    await route.fulfill({ json: report() });
  });
  await page.route('**/api/devices/e2e/queue/catch-up?*', async (route) => {
    expect(route.request().method()).toBe('POST');
    goals = [complete, { ...remaining, state: 'queued' }, future];
    await route.fulfill({ json: { added: 1, report: report() } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: '今日目标', exact: true }).click();
  const modal = page.getByRole('dialog', { name: '今日目标' });
  await expect(modal.getByText('领取邮箱奖励', { exact: true })).toBeVisible();
  await expect(modal.getByText('待开放', { exact: true })).toBeVisible();
  await modal.getByRole('button', { name: '编辑清单' }).click();
  await expect(modal.getByText('每日任务', { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('daily-goals-edit.png'), animations: 'disabled' });
  await modal.getByRole('button', { name: '保存清单' }).click();
  await expect(modal.getByText('今日目标清单已保存。')).toBeVisible();
  await modal.getByRole('button', { name: '补跑今日未完成' }).click();
  await expect(modal.getByText('已加入 1 项任务。')).toBeVisible();
  await expect(modal.getByText('已排队', { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('daily-goals.png'), animations: 'disabled' });
});

test('edits a running device name while hardware fields stay locked', async ({ page }, testInfo) => {
  const current: ConsoleSnapshot = { ...snapshot, devices: snapshot.devices.map((device) => ({
    ...device, worker: { ...device.worker, state: 'running' },
  })) };
  await page.routeWebSocket('**/api/ws*', (ws) => ws.send(JSON.stringify({ type: 'snapshot', ...current })));
  await page.route('**/api/snapshot', (route) => route.fulfill({ json: current }));
  await page.route('**/api/devices/e2e', async (route) => {
    expect(route.request().method()).toBe('PATCH');
    expect(route.request().postDataJSON().name).toBe('调整后的名称');
    expect(route.request().postDataJSON().daily_runtime_limit_minutes).toBe(60);
    current.devices[0] = { ...current.devices[0], name: '调整后的名称' };
    await route.fulfill({ json: { ...current.devices[0], hot_reload: true } });
  });
  await page.goto('/');
  await page.getByRole('navigation', { name: '主导航' }).getByText('设置', { exact: true }).click();
  if (testInfo.project.name === 'phone') await page.getByRole('button', { name: '模拟器', exact: false }).first().click();
  await page.getByRole('button', { name: '编辑 离线验收设备', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: '编辑模拟器' });
  await expect(dialog.getByRole('textbox', { name: 'ADB 地址或序列号' })).toBeDisabled();
  await dialog.getByRole('textbox', { name: '模拟器名称' }).fill('调整后的名称');
  await dialog.getByLabel('设备每日运行上限（分钟）').fill('60');
  await page.screenshot({ path: testInfo.outputPath('hot-config.png'), animations: 'disabled' });
  await dialog.getByRole('button', { name: '保存设备' }).click();
  await expect(page.getByRole('region', { name: '通知' }).getByText('已保存，将在下一项任务生效', { exact: true })).toBeVisible();
});

test('issues one shortcut scope and revokes it from mobile control settings', async ({ page }, testInfo) => {
  const token = { id: '0123456789abcdef', scope: 'read_status', device_id: '', account_id: '',
    expires_at: '2026-12-10T08:00:00+08:00' };
  let active = false;
  await page.route('**/api/auth/lan-info', (route) => route.fulfill({ json: {
    lan: true, urls: ['http://192.168.1.10:8765/?pair=offline-fixture'], session_count: 0,
  } }));
  await page.route('**/api/auth/shortcuts', async (route) => {
    if (route.request().method() === 'POST') {
      expect(route.request().postDataJSON()).toMatchObject({ hours: 24, scope: 'read_status' });
      active = true;
      await route.fulfill({ json: { ...token, token: 'yysq_offline-fixture' } });
    } else {
      await route.fulfill({ json: { items: active ? [token] : [] } });
    }
  });
  await page.route('**/api/auth/shortcuts/0123456789abcdef', async (route) => {
    expect(route.request().method()).toBe('DELETE');
    active = false;
    await route.fulfill({ json: { revoked: true } });
  });
  await page.goto('/');
  await page.getByRole('navigation', { name: '主导航' }).getByText('设置', { exact: true }).click();
  await page.getByRole('button', { name: '手机遥控', exact: false }).click();
  await page.getByRole('button', { name: '管理快捷令牌' }).click();
  const dialog = page.getByRole('dialog', { name: '移动端快捷令牌' });
  await expect(dialog.getByLabel('有效期（小时）')).toHaveValue('24');
  await page.screenshot({ path: testInfo.outputPath('shortcut-scope.png'), animations: 'disabled' });
  await dialog.getByRole('button', { name: '签发令牌' }).click();
  await expect(dialog.getByRole('button', { name: '复制 iOS 快捷指令模板' })).toBeVisible();
  await expect(dialog.getByRole('button', { name: '复制 curl 命令' })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('shortcut-created.png'), animations: 'disabled' });
  await dialog.getByRole('button', { name: '撤销', exact: true }).click();
  await page.getByRole('alertdialog').getByRole('button', { name: '撤销令牌' }).click();
  await expect(dialog.getByText('已撤销快捷令牌。', { exact: true })).toBeVisible();
  await expect(dialog.getByText('已签发的令牌', { exact: true })).toHaveCount(0);
});

test('compares dungeon efficiency and projects a stamina shortfall', async ({ page }, testInfo) => {
  await page.route('**/api/stats/roi?*', (route) => route.fulfill({ json: {
    dungeons: [{ id: 'soul-soil', name: '魂土', mean_seconds: 35, rounds_per_hour: 102.9, win_rate: .96, rounds: 50,
      curve: [{ date: '2026-12-08', win_rate: .92 }, { date: '2026-12-09', win_rate: .98 }],
      resources: [{ name: '金币', net: 4120, per_100_stamina: 1030, per_minute: 140 }] }],
    last_stamina: { value: 25, at: '2026-12-09T20:30:00+08:00' },
  } }));
  await page.route('**/api/stats/roi/projection?*', async (route) => {
    const params = new URL(route.request().url()).searchParams;
    expect(params.get('stamina')).toBe('25');
    expect(params.get('goal')).toBe('100');
    await route.fulfill({ json: { can_finish: false, rounds: 10, seconds_required: 350, seconds_remaining: 900,
      stamina_required: 40, tickets_required: 0, seconds_per_round: 35, from_history: true, constraints: ['stamina'] } });
  });
  await page.goto('/');
  await page.getByRole('navigation', { name: '主导航' }).getByText('执行记录', { exact: true }).click();
  await page.getByRole('tab', { name: '统计', exact: true }).click();
  await page.getByRole('button', { name: '副本收益与达标预测' }).click();
  const dialog = page.getByRole('dialog', { name: '副本收益与达标预测' });
  await expect(dialog.getByText('每百体力', { exact: false })).toBeVisible();
  await dialog.getByText('近期胜率', { exact: true }).click();
  await expect(dialog.getByRole('progressbar')).toHaveCount(2);
  await page.screenshot({ path: testInfo.outputPath('dungeon-roi.png'), animations: 'disabled' });
  await dialog.getByLabel('目标进度', { exact: true }).fill('100');
  await dialog.getByLabel('每场进度', { exact: true }).fill('10');
  await dialog.getByLabel('每场体力', { exact: true }).fill('4');
  await dialog.getByLabel('截止时间（北京时间）').fill('2026-12-09 22:00');
  await dialog.getByRole('button', { name: '计算达标预测' }).click();
  await expect(dialog.getByText('体力不足', { exact: true })).toBeVisible();
  await dialog.getByText('体力不足', { exact: true }).scrollIntoViewIfNeeded();
  await page.screenshot({ path: testInfo.outputPath('activity-projection.png'), animations: 'disabled' });
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
});

test('finds commands from the keyboard and opens browser alert preferences', async ({ page }, testInfo) => {
  await page.goto('/');
  const trigger = page.getByRole('button', { name: '命令面板' });
  await expect(trigger).toBeVisible();
  if (testInfo.project.name === 'phone') await trigger.click();
  else await page.keyboard.press('Control+k');
  const palette = page.getByRole('dialog', { name: '命令面板' });
  const search = palette.getByRole('searchbox', { name: '搜索命令' });
  await expect(search).toBeFocused();
  await page.screenshot({ path: testInfo.outputPath('command-menu.png'), animations: 'disabled' });
  await search.fill('执记');
  await expect(palette.getByRole('button', { name: '打开执行记录' })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('command-palette.png'), animations: 'disabled' });
  await search.press('ArrowDown');
  await search.press('Enter');
  await expect(page).toHaveURL(/page=history/);
  await trigger.click();
  await search.fill('音量');
  await search.press('Enter');
  const preferences = page.getByRole('dialog', { name: '浏览器提醒' });
  const volume = preferences.getByRole('slider', { name: '提示音音量' });
  await expect(volume).toBeVisible();
  await page.evaluate(() => {
    const starts = OscillatorNode.prototype.start;
    OscillatorNode.prototype.start = function (when) {
      const tones = document.documentElement.dataset.testTones || '';
      document.documentElement.dataset.testTones = `${tones}${this.frequency.value},`;
      return starts.call(this, when);
    };
  });
  await preferences.getByRole('button', { name: '试听' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-test-tones', '523,659,');
  await page.screenshot({ path: testInfo.outputPath('browser-alerts.png'), animations: 'disabled' });
  await page.keyboard.press('Escape');
  await trigger.click();
  await search.fill('版本更新');
  await search.press('Enter');
  const version = page.getByRole('dialog', { name: '版本更新' });
  await expect(version.getByText('当前版本 0.1.0')).toBeVisible();
  await version.getByRole('button', { name: '检查更新' }).click();
  await expect(version.getByText('发现新版本 0.2.0')).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('version.png'), animations: 'disabled' });
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
});

test('serves the installed shell offline and leaves API responses outside CacheStorage', async ({ context, page }) => {
  await page.goto('/');
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
  await page.evaluate(() => fetch('/api/snapshot').then((response) => response.json()));
  const paths = await page.evaluate(async () => {
    const names = await caches.keys();
    const records = await Promise.all(names.map(async (name) => (await caches.open(name)).keys()));
    return records.flat().map((request) => new URL(request.url).pathname);
  });
  expect(paths).toContain('/');
  expect(paths).toContain('/pwa-192.png');
  expect(paths.some((path) => path.startsWith('/api'))).toBe(false);
  await context.setOffline(true);
  const response = await page.reload({ waitUntil: 'domcontentloaded' });
  expect(response?.fromServiceWorker()).toBe(true);
  await expect(page).toHaveTitle(/MaaPlus/);
});

test('requires a passphrase for credential export and saves a redacted cloud configuration', async ({ page }, testInfo) => {
  await page.goto('/');
  await page.getByRole('navigation', { name: '主导航' }).getByText('设置', { exact: true }).click();
  await page.getByText('存储与反馈', { exact: true }).first().click();
  await page.getByRole('checkbox', { name: '包含推送凭证' }).click();
  await page.getByRole('button', { name: '确认包含' }).click();
  const exportButton = page.getByRole('button', { name: '导出配置' });
  await expect(exportButton).toBeDisabled();
  await page.getByLabel('备份口令', { exact: true }).fill('offline-password');
  const download = page.waitForEvent('download');
  await exportButton.click();
  expect((await download).suggestedFilename()).toMatch(/\.yysbak$/);

  await page.getByRole('button', { name: '配置云同步' }).click();
  const cloud = page.getByRole('dialog', { name: '加密云同步' });
  await cloud.getByLabel('WebDAV 备份文件地址').fill('https://storage.example/backup.yysbak');
  await cloud.getByLabel('备份口令').fill('offline-password');
  await cloud.getByRole('button', { name: '保存同步设置' }).click();
  await expect(cloud.getByText('已保存同步设置')).toBeVisible();
  await expect(cloud.getByLabel('备份口令')).toHaveValue('');
  await page.screenshot({ path: testInfo.outputPath('cloud-settings.png'), animations: 'disabled' });
});

test('starts a squad with distinct accounts and saves a bounded emulator policy', async ({ page }, testInfo) => {
  await page.goto('/');
  const nav = page.getByRole('navigation', { name: '主导航' });
  await nav.getByText('任务方案', { exact: true }).click();
  await page.getByRole('button', { name: '协作组队', exact: true }).click();
  const squad = page.getByRole('dialog', { name: '协作组队' });
  const submit = squad.getByRole('button', { name: '发起协作组队' });
  await expect(submit).toBeDisabled();
  for (const [label, option] of [['司机设备', '验收模拟器1'], ['司机账号', '验收角色1'],
    ['第一名队员设备', '验收模拟器2'], ['第一名队员账号', '验收角色2']]) {
    await squad.getByRole('combobox', { name: label }).click();
    await page.getByRole('option', { name: new RegExp(option) }).click();
  }
  await page.screenshot({ path: testInfo.outputPath('squad.png'), animations: 'disabled' });
  const launch = page.waitForRequest((request) => request.url().endsWith('/api/squads/launch'));
  await submit.click();
  expect((await launch).postDataJSON().members).toEqual([
    { device_id: 'device-0', account_id: 'main' }, { device_id: 'device-1', account_id: 'main' },
  ]);
  await expect(squad).toBeHidden();

  await nav.getByText('设置', { exact: true }).click();
  await page.getByRole('button', { name: '模拟器', exact: true }).click();
  await page.getByRole('button', { name: '应用窗口布局' }).click();
  await page.getByRole('button', { name: '节能设置' }).click();
  const policy = page.getByRole('dialog', { name: '模拟器节能' });
  await policy.getByLabel('等待空闲（秒）').fill('30');
  const save = policy.getByRole('button', { name: '确认节能设置' });
  await expect(save).toBeDisabled();
  await policy.getByLabel('等待空闲（秒）').fill('120');
  await policy.getByRole('checkbox', { name: '启用空闲节能' }).click();
  await policy.getByRole('checkbox', { name: '启动或接管时静音' }).click();
  await policy.getByRole('checkbox', { name: '确认冻屏后重启并续跑单人副本' }).click();
  await page.screenshot({ path: testInfo.outputPath('emulator-power.png'), animations: 'disabled' });
  const put = page.waitForRequest((request) => request.method() === 'PUT' && request.url().endsWith('/api/emulators/power'));
  await save.click();
  expect((await put).postDataJSON()).toMatchObject({ enabled: true, idle_seconds: 120, confirm: true,
    auto_mute_on_start: true, restart_on_frozen: true });
  await expect(policy).toBeHidden();
});
