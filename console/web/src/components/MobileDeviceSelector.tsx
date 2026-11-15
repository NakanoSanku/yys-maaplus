import { Selector } from '@astryxdesign/core/Selector';

export interface MobileDeviceSelectorProps {
  options: Array<{ value: string; label: string }>;
  value: string;
  onChange: (value: string) => void;
}

export function MobileDeviceSelector({ options, value, onChange }: MobileDeviceSelectorProps) {
  return (
    <Selector
      label="切换设备"
      isLabelHidden
      size="sm"
      options={options}
      value={value}
      onChange={onChange}
    />
  );
}

export default MobileDeviceSelector;
