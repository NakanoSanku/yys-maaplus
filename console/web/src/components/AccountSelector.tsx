import { Selector } from '@astryxdesign/core/Selector';
import type { Device } from '../api/types';

export function accountLabel(device?: Device | null, id?: string) {
  const key = id || device?.worker?.current_item?.account_id || device?.current_account_id;
  return key ? (device?.accounts?.[key]?.name || key) : '';
}

export function AccountSelector({ accounts, value, onChange, isPhone, disabled, label = '运行账号',
  inherited = '沿用设备账号' }: {
  accounts?: Device['accounts']; value: string; onChange: (value: string) => void;
  isPhone: boolean; disabled?: boolean; label?: string; inherited?: string;
}) {
  const profiles = Object.values(accounts ?? {});
  if (!profiles.length && !value) return null;
  const options = [{ value: '', label: inherited }, ...profiles.map((profile) => ({
    value: profile.id, label: `${profile.name} · ${profile.server} / ${profile.role}`,
  }))];
  if (value && !profiles.some((profile) => profile.id === value)) options.push({ value, label: `${value}（当前设备未登记）` });
  return <Selector label={label} value={value} options={options} onChange={onChange}
    width="100%" presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={disabled} />;
}
