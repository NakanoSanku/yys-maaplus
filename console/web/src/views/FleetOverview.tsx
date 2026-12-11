import { useEffect, useState, type ReactNode } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { Selector } from '@astryxdesign/core/Selector';
import { Banner } from '@astryxdesign/core/Banner';
import { Card } from '@astryxdesign/core/Card';
import { Heading } from '@astryxdesign/core/Heading';
import { ProgressBar } from '@astryxdesign/core/ProgressBar';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { ChevronRight, ImageOff } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { Device, QueuePreset } from '../api/types';
import { AccountSelector, accountLabel } from '../components/AccountSelector';
import { PanelHeader } from '../components/Panel';
import { RunControls } from '../components/RunControls';
import { useScreenshotFrames } from '../hooks/useScreenshotFrames';
import { deviceStateMeta, queueProgressText } from '../utils/labels';

function CachedPreview({ device, index, interval = 30_000 }: { device: Device; index: number; interval?: number }) {
  const worker = device.worker;
  const [capturedAt, setCapturedAt] = useState('');
  useEffect(() => {
    if (!device.enabled) return;
    let active = true;
    let timer: number;
    const refresh = async () => {
      if (active && !document.hidden) {
        try {
          const shot = await consoleApi.captureScreenshot(device.id, true);
          if (active && shot.captured_at) setCapturedAt(shot.captured_at);
        } catch { /* Keep the most recent frame while a device is disconnected. */ }
      }
      if (active) timer = window.setTimeout(refresh, interval);
    };
    timer = window.setTimeout(refresh, interval < 30000 ? index * 110 : 5000 + index * 900);
    return () => { active = false; window.clearTimeout(timer); };
  }, [device.id, device.enabled, index, interval]);
  const url = worker?.has_screenshot || capturedAt ? consoleApi.screenshotUrl(device.id, capturedAt || worker.last_screenshot_at || 'init', true) : '';
  const { imageUrls, markFailed } = useScreenshotFrames({ url, deviceId: device.id });
  const [preview] = imageUrls;
  return (
    <div className="yys-fleet-preview">
      {preview ? (
        <img src={preview} alt={`${device.name}最近截图`} loading="lazy" decoding="async" onError={markFailed} />
      ) : (
        <span className="yys-fleet-no-preview">
          <ImageOff size={20} aria-hidden="true" />
          <Text type="supporting">暂无截图</Text>
        </span>
      )}
    </div>
  );
}

interface FleetOverviewProps {
  isPhone?: boolean;
  onFocusRemote?: (deviceId: string) => void;
  devices: Device[];
  busyDevices: ReadonlyMap<string, number>;
  onSelectDevice: (deviceId: string) => void;
  onControl: (deviceId: string, action: 'start' | 'pause' | 'resume' | 'skip' | 'stop', manualRunId?: string) => void;
  onGlobal?: (action: 'start' | 'pause' | 'resume' | 'skip' | 'stop') => void;
  presets?: QueuePreset[];
  radar?: ReactNode;
  onApply?: (deviceId: string, presetId: string, start: boolean, accountId?: string) => Promise<boolean>;
  onFailure?: (device: Device) => void;
  onDismiss?: (deviceId: string, runId: string) => void;
}

export function FleetOverview({ isPhone = false, onFocusRemote, devices, busyDevices, onSelectDevice, onControl, onGlobal, presets = [], radar, onApply, onFailure, onDismiss }: FleetOverviewProps) {
  const [layout, setLayout] = useState('cards');
  const [interval, setIntervalMs] = useState('3000');
  const [wallPage, setWallPage] = useState(0);
  const count = layout === 'six' ? 6 : 4;
  const lastPage = Math.max(0, Math.ceil(devices.length/count)-1);
  const page = Math.min(wallPage,lastPage);
  const shown = layout==='cards' ? devices : devices.slice(page*count,(page+1)*count);
  const [selected, setSelected] = useState<string[]>([]);
  const [accounts, setAccounts] = useState<Record<string, string>>({});
  const [preset, setPreset] = useState('');
  const [applying, setApplying] = useState(false);
  const apply = async (ids: string[]) => {
    if (!onApply || !preset || applying) return;
    setApplying(true);
    try { await Promise.allSettled(ids.map((id) => accounts[id] ? onApply(id, preset, false, accounts[id]) : onApply(id, preset, false))); }
    finally { setApplying(false); }
  };
  return (
    <section className="yys-content-column yys-fleet" aria-labelledby="fleet-title">
      <PanelHeader title="多设备总览" id="fleet-title" level={1} />
      <HStack gap={2} align="end" wrap="wrap"><Selector label="总览布局" value={layout} presentation={isPhone?'bottom-sheet':undefined}
        options={[{value:'cards',label:'设备卡片'},{value:'four',label:'2 × 2 实况墙'},{value:'six',label:'3 × 2 实况墙'}]} onChange={value=>{setLayout(value);setWallPage(0);}}/>
        {layout!=='cards'&&<Selector label="画面刷新间隔" value={interval} options={['1500','3000','5000'].map(v=>({value:v,label:Number(v)/1000+' 秒'}))} onChange={setIntervalMs} presentation={isPhone?'bottom-sheet':undefined}/>}
        {layout!=='cards'&&lastPage>0&&<><Button size="sm" variant="secondary" label="上一组设备" isDisabled={page===0} onClick={()=>setWallPage(page-1)}/><Button size="sm" variant="secondary" label="下一组设备" isDisabled={page===lastPage} onClick={()=>setWallPage(page+1)}/></>}
      </HStack>
      {layout==='cards' && radar}
      {onGlobal && <HStack gap={2} wrap="wrap" role="group" aria-label="全部设备控制">
        {([['start', '全部开始'], ['pause', '全部暂停'], ['resume', '全部继续'], ['skip', '全部跳过'], ['stop', '全部停止']] as const)
          .map(([action, label]) => <Button key={action} size="sm" variant={action === 'stop' ? 'destructive' : 'secondary'}
            label={label} onClick={() => onGlobal(action)} />)}
      </HStack>}
      {onApply && presets.length > 0 && <HStack gap={2} align="end" wrap="wrap">
        <Selector label="批量套用方案" presentation={isPhone ? 'bottom-sheet' : undefined} value={preset} options={presets.map((p) => ({ value: p.id, label: p.name }))}
          placeholder="选择方案" onChange={setPreset} />
        <Button label="应用到选中设备" size="sm" variant="secondary" isDisabled={!preset || !selected.length || applying}
          onClick={() => void apply(selected.filter((id) => devices.some((dev) => dev.id === id)))} />
        <Button label="应用到全部设备" size="sm" variant="secondary" isDisabled={!preset || applying}
          onClick={() => void apply(devices.map((d) => d.id))} />
      </HStack>}
      <ul className={'yys-fleet-grid yys-fleet-'+layout} role="list" aria-label={layout==='cards'?'设备总览':'多机实况墙'}>
        {shown.map((device, index) => {
          const meta = deviceStateMeta(device);
          const item = device.worker?.current_item;
          const target = item?.progress_target ?? 0;
          const taskName = item?.task_name || item?.task;
          const progress = item ? queueProgressText(item) : '';
          const hold = device.manual_hold;
          return (
            <li key={device.id} className={hold && layout!=='cards' ? 'yys-fleet-card yys-fleet-hold' : 'yys-fleet-card'}>
              <Card padding={3}>
                <VStack gap={3}>
                  <div className="yys-fleet-card-heading">
                    <Heading level={4} accessibilityLevel={2} className="yys-fleet-device-name">
                      <button type="button" className="yys-fleet-device-link" aria-label={`打开 ${device.name} 的挂机页`}
                        onClick={() => onSelectDevice(device.id)}>
                        <span>{device.name}</span><ChevronRight size={16} className="yys-muted" aria-hidden="true" />
                      </button>
                    </Heading>
                    {accountLabel(device) && <Badge label={accountLabel(device)} variant="neutral" />}
                    <Badge label={meta.label} variant={meta.badgeVariant} />
                  </div>
                  <CachedPreview device={device} index={index} interval={layout==='cards'?30000:Number(interval)} />
                  {onFocusRemote && layout!=='cards' && <Button label="聚焦遥控" size="sm" variant={hold?'primary':'secondary'} onClick={()=>onFocusRemote(device.id)} />}
                  {onApply && layout==='cards' && <CheckboxInput label={`选中 ${device.name}`} value={selected.includes(device.id)}
                    onChange={(checked) => setSelected((ids) => checked ? [...ids, device.id] : ids.filter((id) => id !== device.id))} />}
                  {onApply && selected.includes(device.id) && <AccountSelector label={`${device.name} 套用账号`} accounts={device.accounts}
                    value={accounts[device.id] || ''} isPhone={isPhone} onChange={(value) => setAccounts((cur) => ({ ...cur, [device.id]: value }))} />}
                  {device.last_error && <Banner status="error" title="最近报错" description={device.last_error} collapsible={false}>
                    {onFailure && <Button size="sm" variant="secondary" label="查看现场" onClick={() => onFailure(device)} />}
                  </Banner>}
                  <VStack gap={1}>
                    <HStack align="center" justify="between" gap={2}>
                      {taskName
                        ? <Text weight="semibold" maxLines={1}>{taskName}</Text>
                        : <Text type="supporting">暂无运行任务</Text>}
                      {progress && <Text type="supporting" hasTabularNumbers>{progress}</Text>}
                    </HStack>
                    {item && target > 0 && <ProgressBar label={`${taskName} 进度`} isLabelHidden
                      value={Math.min(item.completed, target)} max={target} />}
                  </VStack>
                  {hold && (
                    <Banner status="warning" container="card" collapsible={false} title="待手动处理"
                      description={hold.reason || hold.task_name} />
                  )}
                  <div className="yys-fleet-card-footer">
                    <Text type="supporting" hasTabularNumbers>待运行 {device.pending_count} 项</Text>
                    <RunControls device={device} busy={busyDevices.has(device.id)}
                      onStart={() => onControl(device.id, 'start')}
                      onContinueManual={(runId) => onControl(device.id, 'start', runId)}
                      onDismissManual={onDismiss && ((runId) => onDismiss(device.id, runId))}
                      onSkip={() => onControl(device.id, 'skip')}
                      onStop={() => onControl(device.id, 'stop')}
                      onPause={() => onControl(device.id, 'pause')}
                      onResume={() => onControl(device.id, 'resume')} />
                  </div>
                </VStack>
              </Card>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
