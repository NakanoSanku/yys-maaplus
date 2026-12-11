import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { TextInput } from '@astryxdesign/core/TextInput';
import { StaleStandby } from './StaleStandby';
import { requestJson } from '../api/client';
import { InlineError, PanelHeader } from '../components/Panel';
import { formatActionableError } from '../utils/labels';

interface PowerPolicy {
  enabled: boolean;
  idle_seconds: number;
  action: 'limit_fps' | 'shutdown';
  idle_fps: number;
  restart_on_daemon_hang: boolean;
  auto_mute_on_start: boolean;
  restart_on_frozen: boolean;
}

const POWER = '/api/emulators/power';

export function EmulatorDesktopSettings({ isPhone, onNotify }: {
  isPhone: boolean; onNotify: (message: string, isError?: boolean) => void;
}) {
  const [layout, setLayout] = useState('grid');
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [policy, setPolicy] = useState<PowerPolicy>();
  const [seconds, setSeconds] = useState('900');
  const [fps, setFps] = useState('15');
  const bounded = (value: string, min: number, max: number) => /^\d+$/.test(value) && Number(value) >= min && Number(value) <= max;
  const read = (value: PowerPolicy) => { setPolicy(value); setSeconds(String(value.idle_seconds)); setFps(String(value.idle_fps)); };

  const work = async (action: () => Promise<void>, popup = false) => {
    setBusy(true); setError('');
    try { await action(); }
    catch (err) {
      if (popup) setError(formatActionableError(err));
      else onNotify(formatActionableError(err), true);
    } finally { setBusy(false); }
  };
  const windowAction = (data: { layout?: string; mute?: boolean }) => work(async () => {
    const { windows, sessions } = await requestJson<{ windows: number; sessions: number }>('/api/emulators/windows', {
      method: 'POST', body: JSON.stringify(data),
    });
    onNotify(data.layout ? `已调整 ${windows} 个托管窗口` : `已调整 ${sessions} 个托管音频会话`);
  });
  const save = () => work(async () => {
    if (!policy) return;
    read(await requestJson<PowerPolicy>(POWER, { method: 'PUT', body: JSON.stringify({ ...policy,
      idle_seconds: Number(seconds), idle_fps: Number(fps), confirm: true }) }));
    setOpen(false);
    onNotify('已保存模拟器节能设置');
  }, true);
  const close = (next: boolean) => { if (!busy) setOpen(next); };

  return <VStack gap={2}>
    <PanelHeader title="窗口与节能" />
    <HStack gap={2} wrap="wrap" align="end">
      <Selector label="窗口布局" value={layout} onChange={setLayout} isDisabled={busy}
        presentation={isPhone ? 'bottom-sheet' : undefined} options={[
          { value: 'grid', label: '两列网格' }, { value: 'right', label: '右侧堆叠' },
          { value: 'secondary', label: '副屏停靠' }, { value: 'minimize', label: '最小化' }, { value: 'restore', label: '恢复' },
        ]} />
      <Button size="sm" label="应用窗口布局" variant="secondary" isDisabled={busy} onClick={() => void windowAction({ layout })} />
    </HStack>
    <HStack gap={2} wrap="wrap">
      <Button size="sm" label="托管模拟器静音" variant="secondary" isDisabled={busy} onClick={() => void windowAction({ mute: true })} />
      <Button size="sm" label="恢复模拟器声音" variant="secondary" isDisabled={busy} onClick={() => void windowAction({ mute: false })} />
      <Button size="sm" label="节能设置" variant="secondary" isDisabled={busy} onClick={() => {
        setOpen(true); void work(async () => read(await requestJson<PowerPolicy>(POWER)), true);
      }} />
    </HStack>
    <Dialog isOpen={open} onOpenChange={close} width={480} maxHeight="84dvh" padding={0}>
      <Layout header={<LayoutHeader padding={3} hasDivider><DialogHeader title="模拟器节能" onOpenChange={close} /></LayoutHeader>}
        content={<LayoutContent padding={3}><VStack gap={3}>
          {policy && <FormLayout>
            <CheckboxInput label="启用空闲节能" value={policy.enabled} onChange={(enabled) => setPolicy({ ...policy, enabled })} isDisabled={busy} />
            <Selector label="空闲处理" value={policy.action} onChange={(value) => setPolicy({ ...policy, action: value === 'shutdown' ? 'shutdown' : 'limit_fps' })}
              presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={busy} options={[
                { value: 'limit_fps', label: '降低支持的模拟器帧率' }, { value: 'shutdown', label: '关闭已托管模拟器' },
              ]} />
            <TextInput label="等待空闲（秒）" inputMode="numeric" value={seconds} onChange={setSeconds} isDisabled={busy} />
            {policy.action === 'limit_fps' && <TextInput label="空闲帧率" inputMode="numeric" value={fps} onChange={setFps} isDisabled={busy} />}
            <CheckboxInput label="ADB 无响应时允许重启已托管实例" value={policy.restart_on_daemon_hang}
              onChange={(restart_on_daemon_hang) => setPolicy({ ...policy, restart_on_daemon_hang })} isDisabled={busy} />
            <CheckboxInput label="启动或接管时静音" value={Boolean(policy.auto_mute_on_start)}
              onChange={(auto_mute_on_start) => setPolicy({ ...policy, auto_mute_on_start })} isDisabled={busy} />
            <CheckboxInput label="确认冻屏后重启并续跑单人副本" value={Boolean(policy.restart_on_frozen)}
              onChange={(restart_on_frozen) => setPolicy({ ...policy, restart_on_frozen })} isDisabled={busy} />
          </FormLayout>}
          {open && <StaleStandby />}
          {error && <InlineError title={error} />}
        </VStack></LayoutContent>} footer={<LayoutFooter padding={3} hasDivider><HStack gap={2} justify="end">
          <Button label="取消" variant="ghost" isDisabled={busy} onClick={() => close(false)} />
          <Button label="确认节能设置" variant="primary" isLoading={busy}
            isDisabled={!policy || !bounded(seconds, 60, 86400) || !bounded(fps, 10, 60)} onClick={() => void save()} />
        </HStack></LayoutFooter>} />
    </Dialog>
  </VStack>;
}
