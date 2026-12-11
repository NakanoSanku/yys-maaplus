import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Heading } from '@astryxdesign/core/Heading';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { TextInput } from '@astryxdesign/core/TextInput';
import { consoleApi } from '../api/client';
import type { Device, GameAccount } from '../api/types';
import { formatActionableError } from '../utils/labels';
import { InlineError } from './Panel';
import { ResponsiveConfirm } from './ResponsiveConfirm';

const ACCOUNT_FIELDS = [
  ['name', '账号名称'], ['id', '账号 ID'], ['channel', '登录渠道'], ['login_id', '登录列表显示名'],
  ['server', '区服'], ['role', '角色名'], ['config_file', '账号配置文件'],
] as const;
const BINDING_FIELDS = ['channel', 'login_id', 'server', 'role', 'config_file'] as const;

export function DeviceEditor({ device, isPhone, close, saved }: {
  device: Device; isPhone: boolean; close: () => void; saved: (hotReload: boolean) => Promise<void>;
}) {
  const [name, setName] = useState(device.name);
  const [serial, setSerial] = useState(device.serial);
  const [adbPath, setAdbPath] = useState(device.adb_path || 'adb');
  const [config, setConfig] = useState(device.config_file);
  const [limit, setLimit] = useState(String(device.daily_runtime_limit_minutes ?? 0));
  const [safe, setSafe] = useState(device.safe_mode);
  const [clone, setClone] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [profiles, setProfiles] = useState(() => Object.values(device.accounts ?? {}).map((profile, key) => ({ key, profile, existing: true })));
  const [expanded, setExpanded] = useState<number | null>(null);
  const [nextKey, setNextKey] = useState(profiles.length);
  const [confirming, setConfirming] = useState(false);
  const running = !['idle', 'error'].includes(device.worker?.state ?? 'idle');
  const activeAccount = device.worker?.current_item?.account_id;
  const hardwareLocked = busy || running;
  const updated = Object.fromEntries(profiles.map(({ profile }) => [profile.id.trim(), {
    ...profile, ...Object.fromEntries(ACCOUNT_FIELDS.map(([field]) => [field, profile[field].trim()])),
  } as GameAccount]));
  const accountChanged = Object.keys(updated).length !== Object.keys(device.accounts ?? {}).length || profiles.some(({profile}) =>
    ACCOUNT_FIELDS.some(([field]) => device.accounts?.[profile.id.trim()]?.[field]?.trim() !== profile[field].trim())
      || (device.accounts?.[profile.id.trim()]?.daily_runtime_limit_minutes ?? 0) !== (profile.daily_runtime_limit_minutes ?? 0));
  const dirty = accountChanged || Number(limit) !== (device.daily_runtime_limit_minutes ?? 0) || safe !== device.safe_mode || name.trim() !== device.name.trim() ||
    serial.trim() !== device.serial.trim() || config.trim() !== device.config_file.trim() || adbPath.trim() !== (device.adb_path || 'adb').trim();
  const changed = profiles.filter(({ profile }) => BINDING_FIELDS.some((field) => device.accounts?.[profile.id.trim()]?.[field]?.trim() !== profile[field].trim()));
  const invalid = profiles.find(({ profile }) => ACCOUNT_FIELDS.some(([field]) => !profile[field].trim())
    || !/^[a-z0-9][a-z0-9_-]{0,47}$/.test(profile.id.trim()) || /^(?:con|prn|aux|nul|(?:com|lpt)\d)$/.test(profile.id.trim())
    || profiles.some(({ profile: other }) => other !== profile
      && (other.id.trim() === profile.id.trim() || (other.server.trim() === profile.server.trim() && other.role.trim() === profile.role.trim()))));
  const invalidLimit = !/^\d{0,4}$/.test(limit) || Number(limit) > 1440
    || profiles.some(({ profile }) => (profile.daily_runtime_limit_minutes ?? 0) > 1440);
  const save = async (confirmed = false) => {
    if (invalid) {
      setExpanded(invalid.key);
      setError('请填写完整账号资料，ID 使用小写英数、横线或下划线。账号 ID 和区服角色组合须唯一。');
      return;
    }
    if (changed.length && !confirmed) { setConfirming(true); return; }
    setConfirming(false);
    setBusy(true);
    try {
      const result = await consoleApi.updateDevice(device.id, { name: name.trim(), serial: serial.trim(), config_file: config.trim(), ...(adbPath.trim() !== (device.adb_path || '').trim() ? { adb_path: adbPath.trim() } : {}), safe_mode: safe, clone_config: clone,
        daily_runtime_limit_minutes: Number(limit),
        ...(accountChanged ? { accounts: updated } : {}),
        ...(confirmed ? { confirm_account_switch: true } : {}) });
      await saved(Boolean(result.hot_reload)); close();
    } catch (e) { setError(formatActionableError(e)); }
    finally { setBusy(false); }
  };
  return <><Dialog isOpen aria-label="编辑模拟器" variant={isPhone ? 'fullscreen' : undefined} purpose="form"
    width={isPhone ? undefined : '38rem'} maxHeight={isPhone ? undefined : '86dvh'}
    onOpenChange={(open) => { if (!open && !busy) close(); }}>
    <Layout height="fill" header={<DialogHeader title="编辑模拟器" hasDivider />}
      content={<LayoutContent padding={0} isScrollable label="设备与账号资料"><Section padding={4} variant="transparent" dividers={['bottom']}><FormLayout direction="vertical">
        {error && <InlineError title={error} />}
        <TextInput label="模拟器名称" value={name} onChange={setName} isDisabled={busy} />
        <TextInput label="ADB 地址或序列号" value={serial} onChange={setSerial} isDisabled={hardwareLocked} />
        <TextInput label="ADB 程序路径" value={adbPath} onChange={setAdbPath} isDisabled={hardwareLocked} />
        <TextInput label="配置文件" value={config} onChange={setConfig} isDisabled={busy || (running && !activeAccount)} />
        <CheckboxInput label="复制当前配置到新文件" value={clone} isDisabled={busy || (running && !activeAccount)} onChange={setClone} />
        <CheckboxInput label="启用试运行次数限制" value={safe} isDisabled={hardwareLocked} onChange={setSafe} />
        <TextInput label="设备每日运行上限（分钟）" description="0 表示关闭上限" inputMode="numeric"
          value={limit} isDisabled={busy} onChange={setLimit} />
      </FormLayout></Section>
      <Section padding={4} variant="transparent"><VStack gap={3}>
        <HStack justify="between" align="center">
          <Heading level={3}>游戏账号</Heading>
          <Button label="添加账号" size="sm" variant="secondary" isDisabled={hardwareLocked || profiles.length >= 100}
            onClick={() => {
              const profile: GameAccount = { id: '', name: '', channel: '', login_id: '', server: '', role: '', config_file: config };
              setProfiles([...profiles, { key: nextKey, profile, existing: false }]); setExpanded(nextKey); setNextKey(nextKey + 1);
            }} />
        </HStack>
        {profiles.map(({ key, profile, existing }) => <details key={key} className="yys-settings-disclosure"
          open={expanded === key} onToggle={(event) => {
            if (event.currentTarget.open) setExpanded(key);
            else setExpanded((old) => old === key ? null : old);
          }}>
          <summary>{profile.name || '新账号'}{profile.server && profile.role ? ` · ${profile.server} / ${profile.role}` : ''}</summary>
          <FormLayout direction="vertical">
            <div className="yys-form-columns">{ACCOUNT_FIELDS.map(([field, label]) =>
              <TextInput key={field} label={label} value={profile[field]} isDisabled={busy || (existing && field === 'id')
                || (running && field !== 'name' && (field !== 'config_file' || !activeAccount || activeAccount === profile.id))}
                placeholder={field === 'id' ? '例如 main' : undefined} width="100%"
                onChange={(value) => setProfiles((current) => current.map((entry) => entry.key === key
                  ? { ...entry, profile: { ...entry.profile, [field]: value } } : entry))} />)}</div>
            <TextInput label="账号每日运行上限（分钟）" description="0 表示关闭上限" inputMode="numeric"
              value={String(profile.daily_runtime_limit_minutes ?? 0)} isDisabled={busy}
              onChange={(value) => { if (/^\d{0,4}$/.test(value)) setProfiles((current) => current.map((entry) => entry.key === key
                ? { ...entry, profile: { ...entry.profile, daily_runtime_limit_minutes: Number(value) } } : entry)); }} />
            <Button label="移除账号资料" size="sm" variant="ghost" isDisabled={hardwareLocked}
              onClick={() => setProfiles(profiles.filter((entry) => entry.key !== key))} />
          </FormLayout>
        </details>)}
      </VStack></Section></LayoutContent>}
      footer={<LayoutFooter padding={4} hasDivider><div className="yys-footer-actions">
        <Button label="取消" variant="ghost" onClick={close} isDisabled={busy} />
        <Button label="保存设备" variant="primary" isDisabled={busy || !dirty || invalidLimit || !adbPath.trim() || !name.trim() || !serial.trim() || !config.trim()
          || (clone && config.trim() === device.config_file)} onClick={() => void save()} />
      </div></LayoutFooter>} />
  </Dialog>
  {confirming && <ResponsiveConfirm isOpen title="允许切换游戏账号？" actionLabel="允许切号并保存"
    actionVariant="primary" cancelLabel="返回核对" onOpenChange={setConfirming} onAction={() => void save(true)}
    description={`「${name}」将按任务切换到以下已登录账号。\n${changed.map(({ profile }) => `${profile.name} · ${profile.server} / ${profile.role}`).join('\n')}`} />}
  </>;
}
