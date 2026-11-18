import { Badge } from '@astryxdesign/core/Badge';
import { Selector } from '@astryxdesign/core/Selector';
import type { Device } from '../api/types';
import { STATE_META, type StateMeta } from '../utils/labels';

export interface MobileDeviceSelectorProps {
  devices: Device[];
  value: string;
  onChange: (value: string) => void;
}

export function MobileDeviceSelector({ devices, value, onChange }: MobileDeviceSelectorProps) {
  const options = devices.map((device) => {
    const { state, current_item: current } = device.worker;
    const meta: StateMeta = !device.enabled ? { label: '已停用', badgeVariant: 'neutral' }
      : state === 'idle' && device.last_error ? { label: '上次失败', badgeVariant: 'error' }
      : STATE_META[state] ?? STATE_META.idle;
    return {
      value: device.id,
      label: device.name,
      description: (
        <span className="mobile-device-option-meta">
          <Badge label={meta.label} variant={meta.badgeVariant} />
          {current && <span>{current.task_name}</span>}
          {device.pending_count > 0 && <span>待执行 {device.pending_count} 项</span>}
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
      options={options}
      value={value}
      onChange={onChange}
      renderValue={(option) => <span className="mobile-device-selector-value" title={option.label}>{option.label}</span>}
    />
  );
}

export default MobileDeviceSelector;
