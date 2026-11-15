import { Card } from '@astryxdesign/core/Card';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import type { HomeViewProps } from '../views/HomeView';
import { STATE_META } from '../utils/labels';
export default function MultiDeviceOverview({ devices, selectedDevice, onSelectDevice, onGlobalControl }: Pick<HomeViewProps, 'devices' | 'selectedDevice' | 'onSelectDevice' | 'onGlobalControl'>) {
 const activeDevice = selectedDevice ?? devices[0];
 return (
        <Card padding={3} variant="default" data-testid="multi-device-overview">
          <div className="multi-device-bar">
            <div className="multi-device-left">
              <span className="multi-device-label">全部设备</span>
              <SegmentedControl
                label="切换设备"
                size="sm"
                value={activeDevice.id}
                onChange={onSelectDevice}
              >
                {devices.map((dev) => {
                  const st = dev.worker?.state ?? 'idle';
                  const meta = STATE_META[st] ?? STATE_META.idle;
                  return (
                    <SegmentedControlItem
                      key={dev.id}
                      value={dev.id}
                      label={`${dev.name} · ${meta.label}`}
                    />
                  );
                })}
              </SegmentedControl>
            </div>

            <MoreMenu
              label="全部设备操作"
              variant="secondary"
              size="sm"
              items={[
                { label: '全部开始', onClick: () => void onGlobalControl('start') },
                { label: '全部暂停', onClick: () => void onGlobalControl('pause') },
                { label: '全部继续', onClick: () => void onGlobalControl('resume') },
                { type: 'divider' },
                { label: '全部跳过当前', onClick: () => void onGlobalControl('skip') },
                { label: '全部停止', variant: 'destructive', onClick: () => void onGlobalControl('stop') },
              ]}
            />
          </div>
        </Card>
 );
}
