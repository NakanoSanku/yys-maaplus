import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Selector } from '@astryxdesign/core/Selector';
import { TextInput } from '@astryxdesign/core/TextInput';
import { consoleApi } from '../api/client';
import type { QueuePreset, TaskCatalogEntry, UiConfig } from '../api/types';
import { formatActionableError } from '../utils/labels';
import { InlineError, PanelHeader } from './Panel';

export function QuickActions({ tasks, presets, canAdmin, busy, isPhone, run, apply }: {
  tasks: TaskCatalogEntry[]; presets: QueuePreset[]; canAdmin: boolean; busy: boolean; isPhone: boolean;
  run: (key: string, times: number) => void; apply: (id: string) => void;
}) {
  const [config, setConfig] = useState<UiConfig>();
  const [draft, setDraft] = useState<UiConfig['quick_actions']>();
  const [key, setKey] = useState('');
  const [count, setCount] = useState('1');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    void consoleApi.getUiConfig().then((value) => { if (active) setConfig(value); },
      (e) => { if (active) setError(formatActionableError(e)); });
    const updated = (event: Event) => { active = false; setConfig((event as CustomEvent<UiConfig>).detail); };
    window.addEventListener('yys-ui-config', updated);
    return () => { active = false; window.removeEventListener('yys-ui-config', updated); };
  }, []);
  const save = async () => {
    if (!draft || !config) return;
    setSaving(true);
    try { setConfig(await consoleApi.saveUiConfig({ ...config, quick_actions: draft })); setDraft(undefined); setError(''); }
    catch (e) { setError(formatActionableError(e)); }
    finally { setSaving(false); }
  };
  const targets = [...tasks.filter((t) => !t.internal).map((t) => ({ value: 'task:' + t.key, label: t.name })),
    ...presets.map((p) => ({ value: 'plan:' + p.id, label: p.name }))];
  const selected = targets.find((t) => t.value === key);
  const task = tasks.find((t) => key === 'task:' + t.key);
  const add = () => {
    if (!draft || !selected) return;
    setDraft([...draft, task ? { task_key: task.key, label: selected.label, default_count: task.takes_times ? Number(count) : 1 }
      : { preset_id: key.slice(5), label: selected.label }]);
    setKey(''); setCount('1');
  };
  if (!config && !error) return null;
  return <section className="yys-card yys-quick-actions" aria-label="快捷开跑">
    <PanelHeader title="快捷开跑" actions={canAdmin && config && !draft &&
      <Button size="sm" variant="ghost" label="编辑快捷任务" onClick={() => setDraft([...config.quick_actions])} />} />
    {error && <InlineError title={error} />}
    <div className="yys-quick-strip">
      {(draft ?? config?.quick_actions ?? []).map((action, index) => <Button key={index} size="sm"
        variant="secondary" label={draft ? `移除 ${action.label}` : `快速开跑 ${action.label}`}
        isDisabled={busy || saving || (!draft && 'preset_id' in action && !presets.some((p) => p.id === action.preset_id))}
        onClick={() => draft ? setDraft(draft.filter((_, i) => i !== index))
          : 'preset_id' in action ? apply(action.preset_id) : run(action.task_key, action.default_count)}>
        {action.label}{draft ? ' ×' : ''}
      </Button>)}
    </div>
    {draft && <FormLayout direction="vertical">
      <Selector label="添加任务或方案" width="100%" value={key} options={targets} hasSearch isDisabled={saving}
        searchPlaceholder="搜索任务或方案" emptySearchText="没有匹配项" presentation={isPhone ? 'bottom-sheet' : undefined} onChange={setKey} />
      {task?.takes_times && <TextInput label="运行次数" value={count} onChange={setCount} inputMode="numeric" />}
      <div className="yys-panel-actions">
        <Button label="加入快捷栏" size="sm" variant="secondary" isDisabled={!selected || saving || draft.length >= 24
          || Boolean(task?.takes_times && (!/^\d+$/.test(count) || !Number.isSafeInteger(Number(count)) || Number(count) < 1))} onClick={add} />
        <Button label="取消" size="sm" variant="ghost" isDisabled={saving} onClick={() => setDraft(undefined)} />
        <Button label="保存快捷栏" size="sm" variant="primary" isDisabled={saving} onClick={() => void save()} />
      </div>
    </FormLayout>}
  </section>;
}
