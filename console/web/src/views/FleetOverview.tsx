import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Card } from '@astryxdesign/core/Card';
import { Heading } from '@astryxdesign/core/Heading';
import { ProgressBar } from '@astryxdesign/core/ProgressBar';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { ChevronRight, ImageOff } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { Device } from '../api/types';
import { PanelHeader } from '../components/Panel';
import { RunControls } from '../components/RunControls';
import { useScreenshotFrames } from '../hooks/useScreenshotFrames';
import { deviceStateMeta, queueProgressText } from '../utils/labels';

function CachedPreview({ device }: { device: Device }) {
  const worker = device.worker;
  const url = worker?.has_screenshot ? consoleApi.screenshotUrl(device.id, worker.last_screenshot_at || 'init', true) : '';
  const { imageUrls, markFailed } = useScreenshotFrames({ url, deviceId: device.id });
  const [preview] = imageUrls;
  return (
    <div className="yys-fleet-preview">
      {preview ? (
        <img src={preview} alt={`${device.name}最近截图`} loading="lazy" decoding="async" onError={markFailed} />
      ) : (
        <span className="yys-fleet-no-preview">
          <ImageOff size={20} aria-hidden="true" />
          <Text type="supporting">暂无截图</Text>
        </span>
      )}
    </div>
  );
}

interface FleetOverviewProps {
  devices: Device[];
  busyDevices: ReadonlyMap<string, number>;
  onSelectDevice: (deviceId: string) => void;
  onControl: (deviceId: string, action: 'start' | 'pause' | 'resume', manualRunId?: string) => void;
}

export function FleetOverview({ devices, busyDevices, onSelectDevice, onControl }: FleetOverviewProps) {
  return (
    <section className="yys-content-column yys-fleet" aria-labelledby="fleet-title">
      <PanelHeader title="多设备总览" id="fleet-title" level={1} />
      <ul className="yys-fleet-grid" role="list" aria-label="设备总览">
        {devices.map((device) => {
          const meta = deviceStateMeta(device);
          const item = device.worker?.current_item;
          const target = item?.progress_target ?? 0;
          const taskName = item?.task_name || item?.task;
          const progress = item ? queueProgressText(item) : '';
          const hold = device.manual_hold;
          return (
            <li key={device.id} className="yys-fleet-card">
              <Card padding={3}>
                <VStack gap={3}>
                  <div className="yys-fleet-card-heading">
                    <Heading level={4} accessibilityLevel={2} className="yys-fleet-device-name">
                      <button type="button" className="yys-fleet-device-link" aria-label={`打开 ${device.name} 的挂机页`}
                        onClick={() => onSelectDevice(device.id)}>
                        <span>{device.name}</span><ChevronRight size={16} className="yys-muted" aria-hidden="true" />
                      </button>
                    </Heading>
                    <Badge label={meta.label} variant={meta.badgeVariant} />
                  </div>
                  <CachedPreview device={device} />
                  <VStack gap={1}>
                    <HStack align="center" justify="between" gap={2}>
                      {taskName
                        ? <Text weight="semibold" maxLines={1}>{taskName}</Text>
                        : <Text type="supporting">暂无运行任务</Text>}
                      {progress && <Text type="supporting" hasTabularNumbers>{progress}</Text>}
                    </HStack>
                    {item && target > 0 && <ProgressBar label={`${taskName} 进度`} isLabelHidden
                      value={Math.min(item.completed, target)} max={target} />}
                  </VStack>
                  {hold && (
                    <Banner status="warning" container="card" collapsible={false} title="待手动处理"
                      description={hold.reason || hold.task_name} />
                  )}
                  <div className="yys-fleet-card-footer">
                    <Text type="supporting" hasTabularNumbers>待运行 {device.pending_count} 项</Text>
                    <RunControls device={device} busy={busyDevices.has(device.id)}
                      onStart={() => onControl(device.id, 'start')}
                      onContinueManual={(runId) => onControl(device.id, 'start', runId)}
                      onPause={() => onControl(device.id, 'pause')}
                      onResume={() => onControl(device.id, 'resume')} />
                  </div>
                </VStack>
              </Card>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
