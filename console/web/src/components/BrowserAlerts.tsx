import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { Slider } from '@astryxdesign/core/Slider';
import { VStack } from '@astryxdesign/core/Stack';
import { Switch } from '@astryxdesign/core/Switch';
import { Text } from '@astryxdesign/core/Text';

const KEY = 'yys.console.browser-alerts.v1';
type Outcome = 'hold' | 'failed' | 'done';
const notes: Record<Outcome, number[]> = { hold: [480, 480], failed: [494, 330], done: [523, 659] };
let audio: AudioContext | undefined;

function preferences() {
  try {
    const value = JSON.parse(localStorage.getItem(KEY) || '{}');
    return { desktop: value.desktop === true, sound: value.sound === true,
      volume: typeof value.volume === 'number' ? Math.max(0, Math.min(100, value.volume)) : 35 };
  } catch { return { desktop: false, sound: false, volume: 35 }; }
}

async function enableAudio() {
  if (typeof AudioContext === 'undefined') return false;
  try {
    audio ??= new AudioContext();
    await audio.resume();
    return audio.state === 'running';
  } catch { return false; }
}

export function unlockBrowserAudio() {
  if (preferences().sound) void enableAudio();
}

function tone(outcome: Outcome, volume: number) {
  if (!audio || audio.state !== 'running' || volume === 0) return;
  const context = audio;
  notes[outcome].forEach((frequency, i) => {
    const at = context.currentTime + 0.15 * i;
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    oscillator.frequency.value = frequency;
    gain.gain.setValueAtTime(0, at);
    gain.gain.linearRampToValueAtTime(volume * 0.0011, at + 0.015);
    gain.gain.linearRampToValueAtTime(0, at + 0.12);
    oscillator.connect(gain).connect(context.destination);
    oscillator.start(at);
    oscillator.stop(at + 0.13);
  });
}

export function announceBrowser(outcome: Outcome, caption: string, tag: string) {
  const { desktop, sound, volume } = preferences();
  if (sound) tone(outcome, volume);
  if (desktop && typeof Notification !== 'undefined' && Notification.permission === 'granted') {
    const options = { body: caption, tag, icon: '/pwa-192.png', silent: true };
    if ('serviceWorker' in navigator) {
      void navigator.serviceWorker.getRegistration().then(async (registration) => {
        if (registration) await registration.showNotification('MaaPlus 任务提醒', options);
        else new Notification('MaaPlus 任务提醒', options);
      }).catch(() => {});
    } else {
      try { new Notification('MaaPlus 任务提醒', options); } catch { /* The in-page status is still available. */ }
    }
  }
}

export function BrowserAlerts({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const [value, setValue] = useState(preferences);
  const [message, setMessage] = useState('');
  const supported = typeof Notification !== 'undefined' && window.isSecureContext;
  const update = (patch: Partial<typeof value>) => setValue((previous) => {
    const next = { ...previous, ...patch };
    try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* Browsers may restrict storage. */ }
    return next;
  });
  return <Dialog width={400} padding={0} isOpen={open} onOpenChange={onOpenChange}>
    <Layout header={<LayoutHeader padding={3} hasDivider><DialogHeader title="浏览器提醒" onOpenChange={onOpenChange} /></LayoutHeader>}
      content={<LayoutContent padding={3}><VStack gap={3}>
        <Switch label="系统通知" value={value.desktop} isDisabled={!supported} disabledMessage="需要支持通知的安全页面"
          changeAction={async (enabled) => {
            if (!enabled) { update({ desktop: false }); return; }
            if (await Notification.requestPermission() !== 'granted') {
              setMessage('浏览器未授予通知权限');
              return;
            }
            setMessage('');
            update({ desktop: true });
          }} />
        <Switch label="任务提示音" value={value.sound} changeAction={async (enabled) => {
          if (enabled && !await enableAudio()) { setMessage('浏览器无法播放提示音'); return; }
          update({ sound: enabled });
          setMessage('');
        }} />
        <Slider label="提示音音量" value={value.volume} min={0} max={100} step={5}
          formatValue={(amount) => `${amount}%`} onChange={(volume: number) => update({ volume })} />
        <Button label="试听" variant="secondary" onClick={() => void enableAudio().then((ready) => { if (ready) tone('done', value.volume); })} />
        {message && <Text type="supporting" role="status">{message}</Text>}
      </VStack></LayoutContent>} />
  </Dialog>;
}
