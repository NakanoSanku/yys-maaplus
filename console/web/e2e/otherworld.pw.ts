import { expect, test } from '@playwright/test';
import type { ConsoleSnapshot, SavePresetRequest, TaskCatalogEntry } from '../src/api/types';

const task: TaskCatalogEntry = {
  key: 'otherworld_demon', name: '彼世逢魔', scene: '彼世逢魔', start_hint: '彼世逢魔',
  start_screen: '庭院、町中、逢魔大厅或彼世逢魔。',
  enabled_by_default: false, supports_cut_in: false, takes_times: true,
  category: 'battle', supports_team_preset: true, times_label: '本次挑战上限',
  challenge_options: {
    max_daily_challenges: { label: '每日挑战上限', kind: 'number', min_value: 1, max_value: 99, unit: '次' },
    stamina_reserve: { label: '保留体力', kind: 'number', min_value: 0, max_value: 10_000_000, unit: '点' },
    ticket_reserve: { label: '保留门票', kind: 'number', min_value: 0, max_value: 10_000_000, unit: '张',
      description: '设为正数时，须能在玩法界面核对门票余额才会出战。' },
    lock_team: { label: '开战前锁定阵容', values: [true, false],
      value_labels: { true: '主动锁定并核对', false: '沿用当前阵容状态' } },
  },
};
task.device_options = { enabled: { label: '启用彼世逢魔', values: [false, true] }, ...task.challenge_options };

const snapshot: ConsoleSnapshot = {
  server_boot_id: 'otherworld-browser-only', tasks: [task], presets: [], schedules: { rules: [], missed: [] },
  queues: { e2e: [] }, devices: [{
    id: 'e2e', name: '离线验收设备', serial: '127.0.0.1:15999', adb_path: 'adb', config_file: 'config.toml',
    enabled: true, safe_mode: true, identity: 'browser-only', last_error: '', queue_length: 0, pending_count: 0,
    next_schedule_at: '', worker: { device_id: 'e2e', state: 'idle', last_error: '', current_item: null,
      has_screenshot: false, last_screenshot_at: '' },
  }],
};

test('updates Otherworld Demon defaults and saves a plan with explicit limits', async ({ page }, testInfo) => {
  const consoleErrors: string[] = [];
  page.on('pageerror', (error) => consoleErrors.push(error.message));
  await page.addInitScript((theme) => localStorage.setItem('yys.console.theme.v1', theme),
    testInfo.project.name === 'desktop-dark' ? 'dark' : 'light');
  await page.routeWebSocket('**/api/ws*', (ws) => ws.send(JSON.stringify({ type: 'snapshot', ...snapshot })));
  const config = { path: 'config.toml', exists: true, raw_toml: '', validation_error: '', settings: {
    otherworld_demon: { enabled: false, times: 1, max_daily_challenges: 1, stamina_reserve: 0, ticket_reserve: 0,
      lock_team: true, preset_enabled: false, preset: '1-1', timeout_ms: 900_000, wait_timeout_ms: 30_000,
      battle_timeout_ms: 300_000, prepare_stable_ms: 1200 },
  } };
  const changes: Array<{ confirmed: boolean; patch: { otherworld_demon: Partial<typeof config.settings.otherworld_demon> } }> = [];
  let savedPlan: SavePresetRequest | undefined;
  await page.route('**/api/**', async (route) => {
    const pathname = new URL(route.request().url()).pathname;
    const method = route.request().method();
    if (pathname === '/api/config' && method === 'POST') {
      const payload = route.request().postDataJSON() as typeof changes[number];
      changes.push(payload);
      if (payload.patch.otherworld_demon.enabled && !payload.confirmed) {
        return route.fulfill({ json: { saved: false, requires_confirmation: true, path: config.path, warnings: [{
          key: 'otherworld_demon.enabled', label: 'otherworld_demon.enabled', old_value: false, new_value: true,
          reason: '此配置允许使用资源，需确认后生效。',
        }] } });
      }
      Object.assign(config.settings.otherworld_demon, payload.patch.otherworld_demon);
      return route.fulfill({ json: { ...config, saved: true, warnings: [], backup_path: '' } });
    }
    if (pathname === '/api/presets' && method === 'POST') {
      savedPlan = route.request().postDataJSON() as SavePresetRequest;
      return route.fulfill({ json: { ...savedPlan, id: 'otherworld-review', created_at: '', updated_at: '' } });
    }
    const replies: Record<string, unknown> = {
      '/api/auth/status': { lan: false, remote: false, paired: true, can_admin: true },
      '/api/snapshot': snapshot,
      '/api/devices': { devices: snapshot.devices },
      '/api/devices/e2e/queue': { items: [] },
      '/api/devices/e2e/logs': { entries: [] },
      '/api/devices/e2e/task-defaults': { defaults: { otherworld_demon: config.settings.otherworld_demon } },
      '/api/devices/e2e/roster-presets': { updated_at: '', groups: [] },
      '/api/presets': { presets: [] },
      '/api/schedules': snapshot.schedules,
      '/api/ui-config': { favorite_tasks: [], tips_enabled: false },
      '/api/config': config,
    };
    return route.fulfill(pathname in replies ? { json: replies[pathname] }
      : { status: 404, json: { detail: '离线验收接口' } });
  });
  await page.goto('/');
  const nav = page.getByRole('navigation', { name: '主导航' });
  await nav.getByText('设置', { exact: true }).click();
  await page.getByText('任务配置', { exact: true }).first().click();
  const defaults = page.getByRole('region', { name: '战斗默认选项' });
  const dailyDefault = defaults.getByRole('textbox', { name: '每日挑战上限', exact: true });
  const enabled = defaults.getByRole('checkbox', { name: '启用彼世逢魔', exact: true });
  await expect(dailyDefault).toHaveValue('1');
  await enabled.check();
  await dailyDefault.fill('2');
  await defaults.getByRole('textbox', { name: '保留体力', exact: true }).fill('80');
  await defaults.getByRole('combobox', { name: '开战前锁定阵容', exact: true }).scrollIntoViewIfNeeded();
  await page.screenshot({ path: testInfo.outputPath('otherworld-defaults.png'), animations: 'disabled' });
  await page.getByRole('button', { name: '保存偏好' }).click();
  await expect(page.getByText('确认自动操作开关', { exact: true })).toBeVisible();
  await expect(page.getByText(/彼世逢魔 · 启用自动操作/)).toBeVisible();
  await page.getByRole('button', { name: '确认保存' }).click();
  await expect.poll(() => changes.at(-1)).toMatchObject({
    confirmed: true, patch: { otherworld_demon: { enabled: true, max_daily_challenges: 2, stamina_reserve: 80 } },
  });
  await expect(dailyDefault).toHaveValue('2');
  await expect(page.getByRole('button', { name: '保存偏好' })).toHaveCount(0);
  await expect(page.getByRole('region', { name: '通知' }).getByText('偏好设置已保存', { exact: true }))
    .toBeHidden({ timeout: 10_000 });

  await nav.getByText('任务方案', { exact: true }).click();
  await page.getByRole('button', { name: '新建方案' }).click();
  await page.getByLabel('方案名称').fill('彼世计划');
  await page.getByRole('button', { name: '添加任务', exact: true }).click();
  await page.getByRole('button', { name: '添加 彼世逢魔', exact: true }).click();
  const customize = page.getByTestId('task-customize-modal');
  await customize.getByRole('button', { name: '5 次', exact: true }).click();
  await customize.getByRole('textbox', { name: '每日挑战上限', exact: true }).fill('3');
  await customize.getByRole('textbox', { name: '保留体力', exact: true }).fill('100');
  await customize.getByRole('textbox', { name: '保留门票', exact: true }).fill('0');
  await customize.getByRole('combobox', { name: '开战前锁定阵容' }).click();
  await page.getByRole('option', { name: '主动锁定并核对', exact: true }).click();
  await customize.getByRole('button', { name: '队伍预设 按设备配置' }).click();
  await page.getByRole('option', { name: '1-2 · 第 1 组第 2 队', exact: true }).click();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
  await page.screenshot({ path: testInfo.outputPath('otherworld-plan-options.png'), animations: 'disabled' });
  await customize.getByRole('button', { name: '添加到方案' }).click();
  await expect(customize).toBeHidden();
  await page.getByRole('button', { name: '保存方案' }).click();
  await expect.poll(() => savedPlan).toMatchObject({ name: '彼世计划', items: [{
    task: 'otherworld_demon', times: 5,
    options: { team_preset: '1-2', max_daily_challenges: 3, stamina_reserve: 100, ticket_reserve: 0, lock_team: true },
  }] });
  expect(consoleErrors).toEqual([]);
});
