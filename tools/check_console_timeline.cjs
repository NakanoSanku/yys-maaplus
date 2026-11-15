/* Build first. Zero-device yys console on 8883; dedicated agent-browser-cli tab.
 * Browser fixtures block ALL mutations. No device access or ADB. */
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const tab = Number(process.argv[2]);
assert(Number.isInteger(tab) && tab > 0);
const dist = path.join(root, 'console/web/dist');
const fixture = path.join(dist, 'timeline-review.html');
const evalFile = path.join(root, '.tmp/timeline-browser-eval.js');
const report = [];
function cli(...args) {
  const value = JSON.parse(execFileSync(process.env.AGENT_BROWSER_CLI_BIN || 'agent-browser-cli', args, { encoding: 'utf8', timeout: 30000 }));
  assert(value.ok, JSON.stringify(value)); return value.result;
}
function evaluate(code) {
  fs.writeFileSync(evalFile, `return (${code});`);
  return cli('exec', '--tab', String(tab), '--file', evalFile).js_return;
}
function cdp(method, params) { return cli('exec', JSON.stringify({ cmd: 'cdp', tabId: tab, method, params })); }
function until(code) {
  fs.writeFileSync(evalFile, `return (${code});`);
  return cli('exec', '--tab', String(tab), '--file', evalFile, '--wait-js', `return (${code});`, '--wait-timeout', '10');
}
function click(text) {
  evaluate(`(() => {const e=[...document.querySelectorAll('button,[role="button"]')].find(e=>e.textContent.trim().startsWith(${JSON.stringify(text)})||e.ariaLabel===${JSON.stringify(text)}); if(!e)throw Error(${JSON.stringify(text)});e.click();return true;})()`);
}
function geometry() {
  return evaluate(`(() => {const cards=[...document.querySelectorAll('.timeline-card,.nextup-row,dialog[open]')];return {width:innerWidth,doc:document.documentElement.scrollWidth,overflows:cards.filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>({text:e.textContent.slice(0,60),width:e.clientWidth,scroll:e.scrollWidth})),errors:window.reviewErrors};})()`);
}
async function main() {
  const base = 'http://127.0.0.1:8883';
  const snap = await (await fetch(base + '/api/snapshot')).json();
  assert.equal(snap.devices.length, 0, 'Server must contain NO devices');
  assert.deepEqual((await (await fetch(base + '/api/timeline')).json()).entries, []);
  const device = {id:'one', name:'离线演示设备', serial:'fixture', enabled:true, safe_mode:true, config_file:'config.live.toml', queue_length:2, pending_count:2,
    worker:{device_id:'one',state:'running',current_item:null,has_screenshot:false,last_error:'',last_screenshot_at:''}};
  const item = {id:'q1',task:'liudao',task_name:'六道椒图',times:1,completed:0,status:'pending',options:{},error:'',created_at:'',started_at:'',finished_at:'',schedule_id:''};
  snap.devices = [device, {...device,id:'two',name:'离线小号',worker:{...device.worker,device_id:'two'}}];
  snap.queues = {one:[item,{...item,id:'q2',task:'mail',task_name:'领取邮箱'}],two:[]};
  const now = new Date(2026,10,15,23,50).toISOString();
  const time = (day,h,m) => new Date(2026,10,day,h,m).toISOString();
  const entry = {id:'run',device_id:'one',device_name:device.name,source:'running',task_key:'solo',task_name:'单人副本',times:3,completed:1,status:'running',planned_at:'',expected_start:time(15,23,49),expected_end:time(15,23,51),estimate_seconds:135,estimate_basis:'default',schedule_id:'',schedule_name:'',queue_item_id:'',auto_start:true,note:''};
  const longName = '深夜领取奖励与连续探索安排'.repeat(6);
  const rule = {id:'rule',name:longName,device_id:'one',kind:'daily',time_hhmm:'00:05',weekdays:[0,1,2,3,4,5,6],enabled:true,target_type:'task',target_key:'mail',times:1,options:{},auto_start:true,next_run_at:time(16,0,5)};
  snap.schedules.rules = [rule];
  const entries = [
    {...entry,id:'hist-history',source:'history',status:'failed',expected_start:time(15,22,0),expected_end:time(15,22,1),note:'离线失败报告'},
    entry,
    {...entry,id:'q1',source:'queue',task_key:'liudao',task_name:'六道椒图',queue_item_id:'q1',times:1,completed:0,expected_start:time(15,23,51),expected_end:time(16,0,10)},
    {...entry,id:'q2',source:'queue',task_key:'mail',task_name:'领取邮箱',queue_item_id:'q2',times:1,completed:0,expected_start:time(16,0,10),expected_end:time(16,0,11)},
    {...entry,id:'schedule',source:'schedule',task_key:'mail',task_name:'领取邮箱',schedule_id:'rule',schedule_name:longName,expected_start:time(16,0,11),expected_end:time(16,0,12),note:'前面任务未完成，会顺延'},
  ];
  const script = `(() => {
    window.reviewErrors=[];window.addEventListener('error',e=>window.reviewErrors.push(e.message));
    window.addEventListener('unhandledrejection',e=>window.reviewErrors.push(String(e.reason)));
    const snap=${JSON.stringify(snap)},entries=${JSON.stringify(entries)},now=${JSON.stringify(now)};
    const nativeFetch=window.fetch.bind(window);
    window.fetch=async(url,init)=>{
      if(init?.method && init.method!=='GET')throw Error('Mutation blocked by review');
      const p=String(url);
      if(p==='/api/auth/status')return Response.json({lan:true,remote:true,paired:true,can_admin:false});
      if(p==='/api/snapshot')return Response.json(snap);
      if(p.startsWith('/api/timeline')){const id=new URL(p,location.href).searchParams.get('device_id');return Response.json({now,hours:24,device_id:id,entries:id==='two'?[]:entries});}
      if(p.startsWith('/api/history'))return Response.json({items:[]});
      if(p.startsWith('/api/devices/')&&p.endsWith('/queue'))return Response.json({items:snap.queues.one});
      if(p.includes('/logs'))return Response.json({entries:[]});
      return nativeFetch(url,init);
    };
    window.WebSocket=class{static OPEN=1;readyState=1;constructor(){queueMicrotask(()=>this.onopen?.());}send(){}close(){}};
    localStorage.setItem('yys-console-guide-progress',JSON.stringify({completed:true,dismissed:false,currentStep:0}));
    localStorage.setItem('yys-console-theme',new URL(location.href).searchParams.get('theme')||'light');
  })();`;
  const html = fs.readFileSync(path.join(dist,'index.html'),'utf8');
  fs.writeFileSync(fixture,html.replace('<head>',`<head><script>${script}</script>`));
  try {
    for(const width of [360,800,1280]) for(const theme of ['light','dark']) {
      cdp('Emulation.setDeviceMetricsOverride',{width,height:800,deviceScaleFactor:1,mobile:width===360});
      evaluate(`location.href='/timeline-review.html?theme=${theme}&width=${width}'`);
      until(`!!document.querySelector('[data-testid="nextup-item-q1"]')`);
      let dims=geometry(); assert(dims.doc<=width && dims.overflows.length===0,JSON.stringify(dims));
      assert.equal(evaluate(`document.querySelectorAll('.nextup-row').length`),4);
      const loaded = evaluate(`performance.getEntriesByType('resource').map(e=>e.name).filter(n=>n.includes('SchedulesView'))`);
      assert.deepEqual(loaded,[],'Full timeline must not load on Home');
      click('查看完整时间轴');
      until(`!!document.querySelector('[data-testid="timeline-now-marker"]')`);
      dims=geometry(); assert(dims.doc<=width && dims.overflows.length===0,JSON.stringify(dims));
      assert.equal(evaluate(`!!document.querySelector('[data-testid="timeline-day-明天"]')`),true);
      cli('screenshot','--tab',String(tab),'--out',path.join(root,`.tmp/timeline-${width}-${theme}.png`));
      evaluate(`(() => {document.querySelector('[data-testid="timeline-card-q1"]').click();return true;})()`);
      until(`!!document.querySelector('dialog[open]')`);
      until(`document.querySelector('dialog[open]').getBoundingClientRect().right<=innerWidth+1`);
      dims=geometry(); assert(dims.doc<=width && dims.overflows.length===0,JSON.stringify(dims));
      const panel=evaluate(`(() => {const d=document.querySelector('dialog[open]'),r=d.getBoundingClientRect();return {w:r.width,h:r.height,left:r.left,buttons:[...d.querySelectorAll('button')].map(e=>({text:e.textContent,disabled:e.disabled})),text:d.textContent};})()`);
      if(width===360)assert(panel.w===360 && panel.h===800 && Math.abs(panel.left)<1,JSON.stringify(panel));
      assert(panel.text.includes('购买柔风') && panel.text.includes('已实测'));
      assert(panel.buttons.some(b=>b.text==='下移'&&!b.disabled),'Paired phone may reorder');
      assert(panel.buttons.some(b=>b.text==='删除'&&!b.disabled),'Paired phone may remove with confirmation');
      cli('screenshot','--tab',String(tab),'--out',path.join(root,`.tmp/timeline-detail-${width}-${theme}.png`));
      click('删除');until(`!!document.querySelector('[role="alertdialog"]')`);click('取消');
      click('关闭');until(`!document.querySelector('dialog[open]')`);
      click('计划列表');until(`document.body.innerText.includes('保存寄养设置')`);
      assert.deepEqual(evaluate('window.reviewErrors'),[]);
      report.push({width,theme,doc:dims.doc,panel:{width:panel.w,height:panel.h},remoteActions:true,lazy:true});
      console.log(`PASS ${width} ${theme}`);
    }
    const entryPath=html.match(/src="(\/assets\/index-[^"]+\.js)"/)[1];
    const bytes=fs.statSync(path.join(dist,entryPath)).size;
    assert(bytes<=480000,`Entry budget exceeded: ${bytes}`);
    report.push({entry:entryPath,bytes});
    fs.writeFileSync(path.join(root,'.tmp/timeline-browser-results.json'),JSON.stringify(report,null,2));
    console.log(JSON.stringify(report,null,2));
  } finally {fs.unlinkSync(fixture);}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
