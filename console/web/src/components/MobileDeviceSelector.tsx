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
  const byName = new Map<string, number>();
  const bySerial = new Map<string, number>();
  for (const device of devices) {
    const name = device.name.trim().toLowerCase();
    byName.set(name, (byName.get(name) ?? 0) + 1);
    bySerial.set(device.serial, (bySerial.get(device.serial) ?? 0) + 1);
  }
  const identifiers = new Map<string, string>();
  const options = devices.map((device) => {
    const name = device.name.trim().toLowerCase();
    const identifier = device.serial && bySerial.get(device.serial) === 1 ? device.serial : device.id;
    const showIdentifier = (byName.get(name) ?? 0) > 1;
    if (showIdentifier) identifiers.set(device.id, identifier);
    const current = device.worker?.current_item;
    const meta = deviceStateMeta(device);
    const target = current?.progress_target ?? 0;
    return {
      value: device.id,
      label: device.name,
      description: (
        <>
          {showIdentifier && <span className="mobile-device-option-address console-muted">{identifier}</span>}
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
        </>
      ),
    };
  });
  return (
    <Selector
      label="切换设备"
      isLabelHidden
      size="sm"
      presentation="bottom-sheet"
      options={options}
      value={value}
      onChange={onChange}
      renderOption={(option) => (
        <span className="mobile-device-option">
          <strong>{option.label}</strong>
          {option.description}
        </span>
      )}
      renderValue={(option) => {
        const identifier = identifiers.get(option.value);
        const title = identifier ? `${identifier} · ${option.label}` : option.label;
        return <span className="mobile-device-selector-value" title={title}>{title}</span>;
      }}
    />
  );
}

export default MobileDeviceSelector;
