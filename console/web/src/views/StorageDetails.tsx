import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { consoleApi } from '../api/client';
import type { CleanupPolicy, CleanupResult, MaintenanceStatus } from '../api/types';
import { formatActionableError, formatBytes } from '../utils/labels';

const fields = [
  ['images_days', '截图保留天数'], ['run_days', '运行记录保留天数'], ['runs_max_bytes', '运行记录上限（MiB）'],
  ['native_keep', '保留原生日志数'], ['native_days', '原生日志保留天数'], ['protect_hours', '保护最近小时数'],
] as const;

export function StorageDetails({ status, admin, onSave, onNotify }: {
  status: MaintenanceStatus;
  admin: boolean;
  onSave: (policy: CleanupPolicy) => Promise<void>;
  onNotify: (text: string, error?: boolean) => void;
}) {
  const [draft, setDraft] = useState(status.policy);
  const policyKey = JSON.stringify(status.policy);
  useEffect(() => { setDraft(JSON.parse(policyKey) as CleanupPolicy); }, [policyKey]);
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<CleanupResult>();
  const act = async (save: boolean) => {
    setBusy(true);
    try {
      if (save) { await onSave(draft); setPreview(undefined); onNotify('保留策略已保存'); }
      else setPreview(await consoleApi.runMaintenance(true));
    } catch (error) { onNotify(formatActionableError(error), true); }
    finally { setBusy(false); }
  };
  const result = preview ?? status.last_result;
  return <VStack gap={3}>
    <HStack wrap="wrap" gap={3}>
      {([['runs', '运行记录'], ['native', '原生日志'], ['captures', '抓取截图']] as const).map(([key, label]) =>
        <Text key={key} type="supporting">{label} {formatBytes(status.usage[key] ?? 0)}</Text>)}
    </HStack>
    {result && <Text type="supporting">{result.dry_run ? '清理预览' : '上次清理'} · {result.finished_at?.replace('T', ' ').slice(0, 16)} ·
      {result.dry_run ? ' 可释放 ' : ' 已释放 '}{formatBytes(result.freed_bytes)} · {result.runs_removed} 条记录、{result.images_removed} 张截图、{result.logs_removed} 个日志</Text>}
    {result?.errors?.map((error, index) => <Text key={index} type="supporting">{error}</Text>)}
    {admin && <details className="yys-settings-disclosure">
      <summary>存储保留策略</summary>
      <div className="yys-form-columns">{fields.map(([key, label]) => {
        const factor = key === 'runs_max_bytes' ? 1048576 : 1;
        return <NumberInput key={key} label={label} isIntegerOnly min={key === 'protect_hours' ? 1 : 0} value={Math.round(draft[key] / factor)}
          isDisabled={busy} onChange={(value) => { if (value != null) setDraft((current) => ({ ...current, [key]: Math.round(value) * factor })); }} />;
      })}</div>
      <HStack wrap="wrap" gap={2}>
        <Button size="sm" label="保存保留策略" variant="primary" isDisabled={busy} onClick={() => void act(true)} />
        <Button size="sm" label="预览当前策略清理结果" variant="secondary" isDisabled={busy || JSON.stringify(draft) !== JSON.stringify(status.policy)}
          onClick={() => void act(false)} />
      </HStack>
    </details>}
  </VStack>;
}
