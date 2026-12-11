import { useEffect, useId, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Code } from '@astryxdesign/core/Code';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { Section } from '@astryxdesign/core/Section';
import type { EmulatorInstance } from '../../api/types';
import { DeviceEditor } from '../../components/DeviceEditor';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Switch } from '@astryxdesign/core/Switch';
import { Text } from '@astryxdesign/core/Text';
import { Token } from '@astryxdesign/core/Token';
import { VisuallyHidden } from '@astryxdesign/core/VisuallyHidden';
import { MonitorSmartphone, Plus, Trash2 } from 'lucide-react';
import { consoleApi } from '../../api/client';
import type { Device } from '../../api/types';
import { DeviceConnectCard } from '../../components/DeviceConnectCard';
import { InlineError, PanelHeader } from '../../components/Panel';
import { ResponsiveConfirm } from '../../components/ResponsiveConfirm';
import { formatActionableError } from '../../utils/labels';
import { EmulatorCenter } from '../EmulatorCenter';
import { ClusterFleetPanel } from '../ClusterFleetPanel';
import { EmulatorDesktopSettings } from '../EmulatorDesktopSettings';
import { PendingJournals } from '../PendingJournals';
import type { SettingsViewProps } from '../SettingsView';

type DeviceControlsProps = Pick<SettingsViewProps, 'onNotify' | 'onRefresh'> & { visible: boolean; canManageLocalSettings: boolean };

export function useDeviceManagement({ visible, canManageLocalSettings, onNotify, onRefresh }: DeviceControlsProps) {
  const deviceSwitchBaseId = useId();
  const [addingDevice, setAddingDevice] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Device | null>(null);
  const [deletingDevice, setDeletingDevice] = useState(false);
  const [editingDevice, setEditingDevice] = useState<Device>();
  const [deviceBusyId, setDeviceBusyId] = useState('');
  const [emulators, setEmulators] = useState<EmulatorInstance[]>();
  const [emulatorBusy, setEmulatorBusy] = useState(false);
  const [emulatorError, setEmulatorError] = useState('');
  const refreshEmulators = async (instance?: EmulatorInstance) => {
    setEmulatorBusy(true);
    setEmulatorError('');
    try {
      if (instance) await consoleApi.launchEmulator(instance.vendor, instance.index);
      setEmulators((await consoleApi.listEmulators()).instances);
      if (instance) onNotify(`已请求启动「${instance.name}」`);
    } catch (error) {
      setEmulatorError(formatActionableError(error, '读取模拟器实例失败'));
    } finally {
      setEmulatorBusy(false);
    }
  };

  const handleCalibrateCourtyard = async (dev: Device) => {
    setDeviceBusyId(dev.id);
    try {
      const { labels } = await consoleApi.calibrateCourtyard(dev.id);
      onNotify(`「${dev.name}」庭院灯笼已校准：${labels.join('、')}`);
    } catch (err) {
      onNotify(formatActionableError(err, '请先打开庭院，再重新校准'), true);
    } finally {
      setDeviceBusyId('');
    }
  };

  const handleDisableSafeMode = async (dev: Device) => {
    setDeviceBusyId(dev.id);
    try {
      await consoleApi.updateDevice(dev.id, { safe_mode: false });
      await onRefresh();
      onNotify(`已解除「${dev.name}」的试运行次数限制`);
    } catch (err) {
      onNotify(formatActionableError(err, '操作失败'), true);
    } finally {
      setDeviceBusyId('');
    }
  };

  const handleToggleDeviceEnabled = async (dev: Device, enabled: boolean) => {
    setDeviceBusyId(dev.id);
    try {
      await consoleApi.updateDevice(dev.id, { enabled });
      await onRefresh();
    } catch (err) {
      onNotify(formatActionableError(err, '更新设备失败'), true);
    } finally {
      setDeviceBusyId('');
    }
  };

  useEffect(() => {
    if (!canManageLocalSettings || !visible) return;
    let current = true;
    Promise.resolve().then(() => consoleApi.listEmulators()).then(reply => { if (current && reply) setEmulators(reply.instances); }).catch(error => { if(current) setEmulatorError(formatActionableError(error)); });
    return () => { current=false; };
  }, [canManageLocalSettings, visible]);

  return {
    deviceSwitchBaseId, addingDevice, setAddingDevice, editingDevice, setEditingDevice, deviceBusyId,
    emulators, emulatorBusy, emulatorError, refreshEmulators, handleCalibrateCourtyard,
    handleDisableSafeMode, handleToggleDeviceEnabled, setDeleteTarget, deleteTarget, deletingDevice,
    setDeletingDevice,
  };
}

interface DeviceSettingsProps extends Pick<SettingsViewProps, 'devices' | 'canAdmin' | 'isPhone' | 'onNotify' | 'onRefresh' | 'onSelectDevice'> {
  activeDevice: Device | null;
  canManageLocalSettings: boolean;
  model: ReturnType<typeof useDeviceManagement>;
}

export function DeviceSettings({ model, devices, canAdmin, isPhone, activeDevice, canManageLocalSettings, onNotify, onRefresh, onSelectDevice }: DeviceSettingsProps) {
  const {
    deviceSwitchBaseId, addingDevice, setAddingDevice, editingDevice, setEditingDevice, deviceBusyId,
    emulators, emulatorBusy, emulatorError, refreshEmulators, handleCalibrateCourtyard,
    handleDisableSafeMode, handleToggleDeviceEnabled, setDeleteTarget,
  } = model;
  return (
    <Card padding={0} className="yys-settings-card-shell">
      <Layout
        height="auto"
        defaultHasDividers
        header={
          <LayoutHeader padding={4}>
            <PanelHeader title="模拟器" level={1} icon={<MonitorSmartphone />}
              actions={canAdmin && (
                <Button
                  label={addingDevice ? '收起' : '添加模拟器'}
                  size="sm"
                  variant={addingDevice ? 'secondary' : 'primary'}
                  icon={addingDevice ? undefined : <Plus size={16} />}
                  aria-expanded={addingDevice}
                  onClick={() => setAddingDevice((v) => !v)}
                />
              )}
            />
          </LayoutHeader>
        }
        content={
          <LayoutContent padding={0} isScrollable={false}>
            <VStack>
              <Section
                variant="transparent"
                padding={4}
                dividers={addingDevice && canAdmin ? ['bottom'] : undefined}
              >
                {devices.length === 0 ? (
                  <EmptyState
                    title="暂未连接任何模拟器"
                    description={canAdmin ? '点击「添加模拟器」扫描并连接本机模拟器。' : '请在电脑端连接模拟器。'}
                    icon={<MonitorSmartphone size={24} aria-hidden="true" />}
                    isCompact
                  />
                ) : (
                  <List edge="flush" hasDividers aria-label="模拟器列表">
                    {devices.map((dev) => {
                      const running = !['idle', 'error'].includes(dev.worker?.state ?? 'idle');
                      const switchLabelId = `${deviceSwitchBaseId}-${dev.id}`;
                      const controls = canAdmin ? (
                        <HStack gap={2} align="center" wrap="wrap">
                          {canManageLocalSettings && <Button label="校准庭院灯笼" size="sm" variant="secondary"
                            isDisabled={Boolean(deviceBusyId) || !['idle', 'error'].includes(dev.worker?.state ?? 'idle')}
                            onClick={() => void handleCalibrateCourtyard(dev)} />}
                          {dev.safe_mode && (
                            <Button
                              label="解除次数限制"
                              size="sm"
                              variant="secondary"
                              isDisabled={deviceBusyId === dev.id || running}
                              onClick={() => void handleDisableSafeMode(dev)}
                            />
                          )}
                          <VisuallyHidden id={switchLabelId}>{`启用 ${dev.name}`}</VisuallyHidden>
                          <Button label={`编辑 ${dev.name}`} variant="ghost" size="sm"
                            onClick={() => setEditingDevice(dev)} />
                          <Switch
                            label="启用"
                            isLabelHidden={isPhone}
                            aria-labelledby={switchLabelId}
                            size="sm"
                            value={dev.enabled}
                            isDisabled={deviceBusyId === dev.id || running}
                            onChange={(val) => void handleToggleDeviceEnabled(dev, val)}
                          />
                          <IconButton
                            label={`删除 ${dev.name}`}
                            tooltip="移除模拟器"
                            icon={<Trash2 size={14} />}
                            size="sm"
                            variant="ghost"
                            isDisabled={deviceBusyId === dev.id}
                            onClick={() => setDeleteTarget(dev)}
                          />
                        </HStack>
                      ) : undefined;
                      return (
                        <ListItem
                          key={dev.id}
                          align="center"
                          label={
                            <HStack gap={1.5} align="center" wrap="wrap">
                              <Text weight="semibold">{dev.name}</Text>
                              {dev.id === activeDevice?.id && <Token size="sm" color="blue" label="当前" />}
                              {dev.safe_mode && <Badge label="试运行限制" variant="warning" />}
                            </HStack>
                          }
                          description={<VStack gap={2} align="start">
                            <Code color="secondary">{dev.serial}</Code>
                            {isPhone && controls}
                          </VStack>}
                          endContent={isPhone ? undefined : controls}
                        />
                      );
                    })}
                  </List>
                )}
              </Section>

              {canManageLocalSettings && <Section variant="transparent" padding={4}><Button label="打开新手引导" size="sm"
                variant="secondary" onClick={() => window.dispatchEvent(new Event('yys-open-guide'))} /></Section>}
              {canManageLocalSettings && activeDevice && <Section variant="transparent" padding={4}>
                <PendingJournals key={activeDevice.id} device={activeDevice} isPhone={isPhone} />
              </Section>}
              {editingDevice && <DeviceEditor key={editingDevice.id}
                device={devices.find((row) => row.id === editingDevice.id) ?? editingDevice} isPhone={isPhone}
                close={() => setEditingDevice(undefined)} saved={async (hotReload) => {
                  await onRefresh();
                  if (hotReload) onNotify('已保存，将在下一项任务生效');
                }} />}
              {canManageLocalSettings && (
                <Section variant="transparent" padding={4}>
                  <VStack gap={2}>
                    <PanelHeader title="本机模拟器实例" actions={<Button size="sm" variant="secondary"
                      label={emulators ? '刷新实例状态' : '查看实例'} isDisabled={emulatorBusy}
                      onClick={() => void refreshEmulators()} />} />
                    {emulatorError && <InlineError title={emulatorError} />}
                    {emulators?.length === 0 && <Text type="supporting">未发现 MuMu 或雷电模拟器实例。</Text>}
                    <EmulatorCenter instances={emulators || []} devices={devices} isPhone={isPhone}
                      onRefresh={async()=>{await refreshEmulators();await onRefresh();}} onNotify={onNotify}/>
                    <ClusterFleetPanel />
                    <EmulatorDesktopSettings isPhone={isPhone} onNotify={onNotify} />
                  </VStack>
                </Section>
              )}
              {addingDevice && canAdmin && (
                <Section variant="transparent" padding={4} role="region" aria-label="添加模拟器">
                  <DeviceConnectCard
                    devices={devices}
                    canAdmin={canAdmin}
                    autoScan
                    compact
                    onConnected={async (devId) => {
                      setAddingDevice(false);
                      await onRefresh();
                      if (devId) onSelectDevice(devId);
                    }}
                    onNotify={onNotify}
                  />
                </Section>
              )}
            </VStack>
          </LayoutContent>
        }
      />
    </Card>
  );
}

export function DeviceRemovalConfirm({ model, onNotify, onRefresh }: Pick<DeviceSettingsProps, 'model' | 'onNotify' | 'onRefresh'>) {
  const {
    deleteTarget, deletingDevice, setDeleteTarget, setDeletingDevice,
  } = model;
  return (
    <ResponsiveConfirm
      isOpen={Boolean(deleteTarget)}
      onOpenChange={(open) => {
        if (!open && !deletingDevice) setDeleteTarget(null);
      }}
      title="移除模拟器"
      description={`确定移除「${deleteTarget?.name ?? ''}」吗？`}
      cancelLabel="取消"
      actionLabel="移除"
      actionVariant="destructive"
      isActionLoading={deletingDevice}
      onAction={async () => {
        if (!deleteTarget || deletingDevice) return;
        setDeletingDevice(true);
        try {
          await consoleApi.deleteDevice(deleteTarget.id);
          setDeleteTarget(null);
          onNotify('已移除模拟器');
          await onRefresh();
        } catch (err) {
          onNotify(formatActionableError(err, '移除失败'), true);
        } finally {
          setDeletingDevice(false);
        }
      }}
    />
  );
}
