import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import type { Device, ScheduleRule } from '../api/types';
import { accountLabel } from './AccountSelector';
import { PanelHeader } from './Panel';

const tasks = new Set(['foster', 'barrier_card', 'guild', 'yinjie', 'demon_encounter', 'kirin']);
export function CountdownRadar({ devices, rules, run }: {
  devices: Device[]; rules: ScheduleRule[]; run: (rule: ScheduleRule) => Promise<void>;
}) {
  const [now, setNow] = useState(Date.now);
  const [running, setRunning] = useState<string[]>([]);
  const upcoming = rules.filter((rule) => rule.enabled && rule.next_run_at && rule.target_type === 'task'
    && (rule.id.startsWith('renewal-') || tasks.has(rule.target_key)) && Number.isFinite(Date.parse(rule.next_run_at)))
    .sort((a, b) => Date.parse(a.next_run_at) - Date.parse(b.next_run_at));
  const active = upcoming.length > 0;
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [active]);
  if (!active) return null;
  return <Card padding={3}><VStack gap={2}>
    <PanelHeader title="续排倒计时" />
    {upcoming.map((rule) => {
      const device = devices.find((item) => item.id === rule.device_id);
      const seconds = Math.max(0, Math.ceil((Date.parse(rule.next_run_at) - now) / 1000));
      const time = seconds >= 3600 ? `${Math.floor(seconds / 3600)} 时 ${Math.floor((seconds % 3600) / 60)} 分`
        : seconds >= 60 ? `${Math.floor(seconds / 60)} 分 ${seconds % 60} 秒` : `${seconds} 秒`;
      return <HStack key={rule.id} gap={2} wrap="wrap" align="center" justify="between">
        <VStack gap={0.5}><Text weight="semibold">{rule.name}</Text>
          <Text type="supporting">{[device?.name || rule.device_id, accountLabel(device, rule.account_id)].filter(Boolean).join(' · ')} · {seconds ? `还有 ${time}` : '即将开始'}</Text></VStack>
        <Button label="立即执行" size="sm" variant="secondary" isLoading={running.includes(rule.id)} onClick={async () => {
          setRunning((ids) => [...ids, rule.id]);
          try { await run(rule); } finally { setRunning((ids) => ids.filter((id) => id !== rule.id)); }
        }} />
      </HStack>;
    })}
  </VStack></Card>;
}
