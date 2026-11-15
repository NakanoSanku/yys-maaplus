/* Offline browser regression checks. Build first; start a ZERO-device console on
 * 127.0.0.1:8881. Usage: node tools/check_console_mobile.cjs <review-tab-id>
 * Requires the existing agent-browser-cli; never sends a mutating API request.
 */
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const tab = Number(process.argv[2]);
assert(Number.isInteger(tab) && tab > 0, 'Pass a dedicated review tab ID');
const dist = path.join(root, 'console/web/dist');
const fixturePath = path.join(dist, 'mobile-review.html');
const evalPath = path.join(root, '.tmp/mobile-browser-eval.js');
const report = [];
function cli(...args) {
  const result = JSON.parse(execFileSync(process.env.AGENT_BROWSER_CLI_BIN || 'agent-browser-cli', args, { cwd: root, encoding: 'utf8', timeout: 30000 }));
  assert(result.ok, JSON.stringify(result));
  return result.result;
}
function evaluate(source) {
  fs.writeFileSync(evalPath, `return (${source});`);
  return cli('exec', '--tab', String(tab), '--file', evalPath).js_return;
}
function cdp(method, params) { return cli('exec', JSON.stringify({ cmd: 'cdp', tabId: tab, method, params })); }
async function until(source) {
  for (let i = 0; i < 20; i++) {
    const value = evaluate(source);
    if (value) return value;
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw Error(`Timed out: ${source}`);
}
function click(text) {
  return evaluate(`(() => { const e = [...document.querySelectorAll('button,[role="button"]')].find(e => e.textContent.trim().startsWith(${JSON.stringify(text)}) || e.getAttribute('aria-label') === ${JSON.stringify(text)}); if (!e) throw Error(${JSON.stringify(text)}); e.click(); return true; })()`);
}
async function main() {
  const snap = await (await fetch('http://127.0.0.1:8881/api/snapshot')).json();
  assert.equal(snap.devices.length, 0, 'Review server must have NO devices');
  const device = { id: 'offline', name: '离线演示设备', serial: 'offline-fixture', adb_path: 'adb',
    config_file: 'config.live.toml', safe_mode: true, enabled: true, identity: 'offline', last_error: '',
    queue_length: 2, pending_count: 2, next_schedule_at: '', worker: { device_id: 'offline', state: 'idle',
      last_error: '', current_item: null, has_screenshot: false, last_screenshot_at: '' } };
  const item = { id: 'q1', task: 'awakening', task_name: '单人觉醒', times: 3, options: {}, status: 'pending',
    completed: 0, result: null, error: '', report_path: '', created_at: '', started_at: '', finished_at: '', schedule_id: '' };
  snap.devices = [device, { ...device, id: 'offline2', name: '离线小号', worker: { ...device.worker, device_id: 'offline2' } }];
  snap.queues = { offline: [item, { ...item, id: 'q2' }], offline2: [] };
  const logs = [{ seq: 1, device_id: 'offline', ts: '2026-11-14T12:34:56Z', level: 'INFO', logger: 'offline',
    task: '单人觉醒', event: '', message: '长日志必须完整换行。'.repeat(60) + '\n' + 'x'.repeat(200) }];
  const script = `(() => {
    const snap = ${JSON.stringify(snap)}, logs = ${JSON.stringify(logs)};
    const realFetch = window.fetch.bind(window);
    window.fetch = async (url, init) => {
      if (init?.method && init.method !== 'GET') throw Error('Review: mutation blocked');
      const p = String(url);
      if (p === '/api/snapshot') return Response.json(snap);
      if (p.startsWith('/api/devices/') && p.endsWith('/queue')) return Response.json({items:snap.queues.offline});
      if (p.startsWith('/api/devices/') && p.includes('/logs')) return Response.json({entries:logs});
      return realFetch(url, init);
    };
    window.WebSocket = class { static OPEN = 1; readyState = 1;
      constructor() { setTimeout(() => this.onopen?.(), 0); } send() {} close() {} };
    localStorage.setItem('yys-console-guide-progress', JSON.stringify({completed:true,dismissed:false,currentStep:0}));
  })();`;
  const html = fs.readFileSync(path.join(dist, 'index.html'), 'utf8').replace('<head>', `<head><script>${script}</script>`);
  fs.writeFileSync(fixturePath, html);
  try {
    for (const width of [360, 430, 768, 1024, 1280]) {
      cdp('Emulation.setDeviceMetricsOverride', { width, height: 800, deviceScaleFactor: 1, mobile: width < 768 });
      evaluate(`(() => { location.href = '/mobile-review.html?v=${width}'; return true; })()`);
      await until(`!!document.querySelector('[data-testid="home-device-workspace"]')`);
      const geometry = evaluate(`(() => {
        const nav = document.querySelector('.mobile-bottom-nav');
        const cards = [...document.querySelectorAll('.quick-action-card,.quick-action-stepper')];
        const small = [...document.querySelectorAll('button')].filter(e => {const r=e.getBoundingClientRect();return r.width && r.height && (r.width<44 || r.height<44)}).map(e=>e.textContent||e.ariaLabel);
        return { width:innerWidth, doc:document.documentElement.scrollWidth, bodyHeight:document.documentElement.scrollHeight,
          nav:!!nav, navHeight:nav?.getBoundingClientRect().height, overflow:cards.filter(e=>e.scrollWidth>e.clientWidth+1).length, small };
      })()`);
      assert(geometry.doc <= width, JSON.stringify(geometry));
      assert.equal(geometry.nav, width < 768);
      if (width < 768) {
        assert.equal(geometry.navHeight, 56);
        assert(geometry.bodyHeight <= 800, 'Page must not scroll behind the app scroll container');
        assert.equal(geometry.overflow, 0, 'Quick count steppers must fit');
        assert.deepEqual(geometry.small, [], 'Phone touch targets');
        const sticky = evaluate(`(() => { const e=document.querySelector('[data-testid="controls-bar"]');let p=e.parentElement;while(p && p.scrollHeight<=p.clientHeight+1)p=p.parentElement;if(!p)throw Error('scroll container missing');p.scrollTop=500;return getComputedStyle(e).position; })()`);
        assert.equal(sticky, 'sticky');
        await until(`document.querySelector('[data-testid="controls-bar"]').getBoundingClientRect().top < 100`);
      }
      report.push({ ...geometry, mode: 'light' });
      if (width >= 768) {
        const sideWidth = await until(`document.querySelector('.astryx-side-nav')?.getBoundingClientRect().width`);
        assert(width < 1024 ? sideWidth < 100 : sideWidth >= 200, `SideNav width ${sideWidth}`);
      }
      if (width === 360) {
        click('查看日志');
        await until(`!!document.querySelector('[data-testid="mobile-log-drawer"]')`);
        await until(`Math.abs(document.querySelector('.console-log-row.is-phone').closest('dialog').getBoundingClientRect().left) < 1`);
        const log = evaluate(`(() => {const e=document.querySelector('.console-log-row.is-phone'), d=e.closest('dialog'); return {w:e.clientWidth,sw:e.scrollWidth,h:e.clientHeight,dh:d.getBoundingClientRect().height,left:d.getBoundingClientRect().left};})()`);
        assert(log.sw <= log.w + 1 && log.h > 80 && log.dh === 800 && Math.abs(log.left) < 1, JSON.stringify(log));
        assert.equal(evaluate(`!!document.querySelector('input[placeholder="筛选关键词或任务名..."]')`), false);
        click('Close');
        await until(`!document.querySelector('dialog[open]')`);
        click('添加任务');
        await until(`!!document.querySelector('[data-testid="add-task-dialog"]')`);
        const sheet = () => evaluate(`(() => {const d=document.querySelector('dialog[open]'), f=d.querySelector('.dialog-footer-actions'), q=d.querySelector('input');return {height:d.getBoundingClientRect().height,bottom:f.getBoundingClientRect().bottom,search:q.getBoundingClientRect().top,font:getComputedStyle(q).fontSize};})()`);
        let dims = sheet();
        assert(dims.height === 800 && dims.bottom > 700 && dims.bottom <= 800 && dims.font === '16px', JSON.stringify(dims));
        cdp('Emulation.setDeviceMetricsOverride', { width: 360, height: 420, deviceScaleFactor: 1, mobile: true });
        dims = await until(`(() => { const d=document.querySelector('dialog[open]');return d.getBoundingClientRect().height === 420; })()`);
        const keyboard = sheet();
        assert(keyboard.search >= 0 && keyboard.search < 250 && keyboard.bottom <= 420, JSON.stringify(keyboard));
        click('取消');
        cdp('Emulation.setDeviceMetricsOverride', { width: 360, height: 800, deviceScaleFactor: 1, mobile: true });
        click('打开新手引导');
        await until(`!!document.querySelector('[data-testid="first-run-guide-dialog"]')`);
        const footer = evaluate(`document.querySelector('.guide-step-footer').getBoundingClientRect().bottom`);
        assert(footer > 700 && footer <= 800, `Guide footer ${footer}`);
        click('跳过');
        click('设置');
        await until(`!!document.querySelector('[data-testid="settings-view"]')`);
        click('关于'); click('切换深色主题');
        click('首页');
        await until(`!!document.querySelector('[data-testid="home-device-workspace"]')`);
        const dark = evaluate(`getComputedStyle(document.querySelector('.mobile-bottom-nav')).backgroundColor`);
        assert.notEqual(dark, 'rgb(255, 255, 255)');
        report.push({ width, mode: 'dark', bottomNav: dark, log, keyboard, guideFooter: footer });
        // Reset via the actual UI so subsequent desktop screenshots remain light.
        click('设置'); await until(`!!document.querySelector('[data-testid="settings-view"]')`);
        click('关于'); click('切换浅色主题');
        click('设备'); click('删除');
        await until(`!!document.querySelector('dialog[open][role="alertdialog"]')`);
        const confirm = evaluate(`(() => {const d=document.querySelector('dialog[open]');return {height:d.getBoundingClientRect().height,bottom:d.querySelector('.dialog-footer-actions').getBoundingClientRect().bottom};})()`);
        assert(confirm.height === 800 && confirm.bottom > 700 && confirm.bottom <= 800, JSON.stringify(confirm));
        click('取消'); click('计划');
        await until(`document.body.innerText.includes('新建计划')`);
        click('新建计划');
        await until(`!!document.querySelector('[data-testid="schedule-dialog"]')`);
        const plan = evaluate(`document.querySelector('[data-testid="schedule-dialog"]').getBoundingClientRect().height`);
        assert.equal(plan, 800);
        click('取消');
        report.push({ width, confirm, planSheetHeight: plan });
      } else {
        if (width < 768) {
          click('设置'); await until(`!!document.querySelector('[data-testid="settings-view"]')`);
          click('关于'); click('切换深色主题'); click('首页');
          await until(`!!document.querySelector('[data-testid="home-device-workspace"]')`);
        } else { click('深色模式'); }
        const dark = await until(`document.querySelector('[data-theme="dark"]') && document.documentElement.scrollWidth`);
        assert(dark <= width);
        report.push({ width, mode: 'dark', doc: dark });
        if (width < 768) {
          click('设置'); await until(`!!document.querySelector('[data-testid="settings-view"]')`);
          click('关于'); click('切换浅色主题');
        } else { click('浅色模式'); }
      }
    }
    // Entry budget is part of the regression contract, not a Vite warning limit.
    const entry = fs.readFileSync(path.join(dist, 'index.html'), 'utf8').match(/src="(\/assets\/index-[^"]+\.js)"/)[1];
    const bytes = fs.statSync(path.join(dist, entry)).size;
    assert(bytes <= 510500, `Entry exceeds pre-change budget: ${bytes}`);
    report.push({ entry, bytes });
    fs.writeFileSync(path.join(root, '.tmp/mobile-browser-results.json'), JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
  } finally { fs.unlinkSync(fixturePath); }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
