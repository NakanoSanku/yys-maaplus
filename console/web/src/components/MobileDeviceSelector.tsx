import { Badge } from '@astryxdesign/core/Badge';
import { Selector } from '@astryxdesign/core/Selector';
import type { Device } from '../api/types';
import { deviceStateMeta } from '../utils/labels';

export interface MobileDeviceSelectorProps {
  devices: Device[];
  value: string;
  onChange: (value: string) => void;
}

export function MobileDeviceSelector({ devices, value, onChange }: MobileDeviceSelectorProps) {
  const hasSearch = devices.length > 5;
  const byName = new Map<string, number>();
  const bySerial = new Map<string, number>();
  for (const device of devices) {
    const name = device.name.trim().toLowerCase();
    byName.set(name, (byName.get(name) ?? 0) + 1);
    bySerial.set(device.serial, (bySerial.get(device.serial) ?? 0) + 1);
  }
  const titles = new Map<string, string>();
  const options = devices.map((device) => {
    const name = device.name.trim().toLowerCase();
    const identifier = device.serial && bySerial.get(device.serial) === 1 ? device.serial : device.id;
    const duplicateName = (byName.get(name) ?? 0) > 1;
    titles.set(device.id, duplicateName ? `${identifier} · ${device.name}` : device.name);
    const current = device.worker?.current_item;
    const meta = deviceStateMeta(device);
    const target = current?.progress_target ?? 0;
    return {
      value: device.id,
      label: hasSearch ? `${device.name} ${device.serial} ${device.id}` : device.name,
      description: (
        <span className="mobile-device-option">
          <strong>{device.name}</strong>
          {(hasSearch || duplicateName) && <span className="mobile-device-option-address console-muted">{identifier}</span>}
          <span className="mobile-device-option-meta">
            <Badge label={meta.label} variant={meta.badgeVariant} />
            {device.pending_count > 0 && <span className="console-muted">待执行 {device.pending_count} 项</span>}
          </span>
          {current && (
            <span className="mobile-device-option-task">
              <span>{current.task_name}</span>
              {target > 0 ? <span className="console-muted mobile-device-option-count">{current.completed} / {target} 次</span>
                : current.completed > 0 && <span className="console-muted mobile-device-option-count">已完成 {current.completed} 次</span>}
            </span>
          )}
          {current && target > 0 && <progress className="mobile-device-option-progress" aria-hidden="true"
            value={current.completed} max={target} />}
        </span>
      ),
    };
  });
  return (
    <Selector
      label="切换设备"
      isLabelHidden
      size="sm"
      presentation="bottom-sheet"
      hasSearch={hasSearch}
      searchPlaceholder="搜索名称、地址或编号"
      emptySearchText="没有匹配的设备"
      options={options}
      value={value}
      onChange={onChange}
      renderOption={(option) => option.description}
      renderValue={(option) => {
        const title = titles.get(option.value) ?? option.label;
        return <span className="mobile-device-selector-value" title={title}>{title}</span>;
      }}
    />
  );
}

export default MobileDeviceSelector;
