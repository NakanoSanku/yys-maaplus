import { useCallback, useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { VStack } from '@astryxdesign/core/Stack';
import { Switch } from '@astryxdesign/core/Switch';
import { Text } from '@astryxdesign/core/Text';
import { Token } from '@astryxdesign/core/Token';
import { HardDrive } from 'lucide-react';
import { consoleApi } from '../../api/client';
import type { Device, MaintenanceStatus } from '../../api/types';
import { FeedbackButton } from '../../components/FeedbackButton';
import { PanelHeader } from '../../components/Panel';
import { formatActionableError, formatBytes } from '../../utils/labels';
import { PackSettings } from '../PackSettings';
import { BackupSettings } from '../BackupSettings';
import { MetricsPanel } from '../MetricsPanel';
import { AuditPanel } from '../AuditPanel';
import { StorageDetails } from '../StorageDetails';
import type { SettingsViewProps } from '../SettingsView';
import { SettingsLoadNotice } from './SettingsLoadNotice';

export function useStoragePolicy({ canAdmin, onNotify }: Pick<SettingsViewProps, 'canAdmin' | 'onNotify'>) {
  const [storage, setStorage] = useState<MaintenanceStatus | null>(null);
  const [storageError, setStorageError] = useState('');
  const [cleaningStorage, setCleaningStorage] = useState(false);

  const loadStorage = useCallback(async () => {
    setStorageError('');
    try {
      setStorage(await consoleApi.getMaintenance());
    } catch (error) {
      setStorageError(formatActionableError(error, '读取存储信息失败'));
    }
  }, []);

  useEffect(() => {
    void loadStorage();
  }, [loadStorage]);

  const handleToggleAutoClean = async (enabled: boolean) => {
    if (!storage || !canAdmin) return;
    try {
      setStorage(await consoleApi.saveMaintenance({ enabled, policy: storage.policy }));
      onNotify(enabled ? '已开启每日自动清理' : '已关闭自动清理');
    } catch (err) {
      onNotify(formatActionableError(err), true);
    }
  };

  const handleCleanNow = async () => {
    if (!canAdmin || cleaningStorage) return;
    setCleaningStorage(true);
    try {
      const res = await consoleApi.runMaintenance(false);
      onNotify(
        res.freed_bytes > 0
          ? `清理完成，已释放 ${formatBytes(res.freed_bytes)}`
          : '当前很干净，没有需要清理的旧缓存',
      );
      await loadStorage();
    } catch (err) {
      onNotify(formatActionableError(err, '清理失败'), true);
    } finally {
      setCleaningStorage(false);
    }
  };

  const totalCacheBytes = (storage?.usage.runs ?? 0) + (storage?.usage.native ?? 0) + (storage?.usage.captures ?? 0);

  return {
    storage, setStorage, storageError, cleaningStorage, loadStorage, handleToggleAutoClean,
    handleCleanNow, totalCacheBytes,
  };
}

interface StoragePageProps extends Pick<SettingsViewProps, 'canAdmin' | 'devices' | 'isPhone' | 'onRefresh' | 'onNotify'> {
  activeDevice: Device | null;
  canManageLocalSettings: boolean;
  model: ReturnType<typeof useStoragePolicy>;
}

export function StorageSettings({ model, canAdmin, activeDevice, canManageLocalSettings, devices, isPhone, onRefresh, onNotify }: StoragePageProps) {
  const {
    storage, setStorage, storageError, cleaningStorage, loadStorage, handleToggleAutoClean,
    handleCleanNow, totalCacheBytes,
  } = model;
  return (
    <Card padding={0} className="yys-settings-card-shell" data-testid="storage-section">
      <Layout
        height="auto"
        defaultHasDividers
        header={
          <LayoutHeader padding={4}>
            <PanelHeader title="存储与反馈" level={1} icon={<HardDrive />}
              meta={storage && <Token size="sm" label={`当前占用 ${formatBytes(totalCacheBytes)}`} />}
              actions={<>
                {canAdmin && storage && (
                  <Button
                    label="一键清理缓存"
                    size="sm"
                    variant="secondary"
                    isLoading={cleaningStorage}
                    onClick={() => void handleCleanNow()}
                  />
                )}
                {activeDevice && <FeedbackButton deviceId={activeDevice.id} isPhone={isPhone} size="sm" />}
              </>}
            />
          </LayoutHeader>
        }
        content={
          <LayoutContent padding={0} isScrollable={false}>
            <VStack>
              <Section variant="transparent" padding={4}>
                <VStack gap={2}>
                  {!storage ? (
                    <SettingsLoadNotice
                      loading="正在读取存储信息…"
                      error={storageError}
                      onRetry={() => void loadStorage()}
                    />
                  ) : canAdmin ? (
                    <Switch
                      label="每天自动清理过期调试截图和旧日志"
                      value={storage.enabled}
                      onChange={(v) => void handleToggleAutoClean(v)}
                    />
                  ) : (
                    <Text type="supporting">缓存清理请在电脑端操作。</Text>
                  )}
                  {storage && <StorageDetails key={JSON.stringify(storage.policy)} status={storage} admin={canAdmin}
                    onSave={(policy) => consoleApi.saveMaintenance({ enabled: storage.enabled, policy }).then(setStorage)}
                    onNotify={onNotify} />}
                  {!activeDevice && <Text type="supporting">连接模拟器后可提交问题反馈。</Text>}
                </VStack>
              </Section>
              <Section variant="transparent" padding={4}><MetricsPanel /></Section>
              {canManageLocalSettings && <Section variant="transparent" padding={4} dividers={['top']}><AuditPanel /></Section>}
              {canManageLocalSettings && <PackSettings isPhone={isPhone} />}
              {canManageLocalSettings && (
                <BackupSettings isPhone={isPhone} onRefresh={onRefresh}
                  importBlocked={devices.some(({ worker }) => worker.state !== 'idle' && worker.state !== 'error')} />
              )}
            </VStack>
          </LayoutContent>
        }
      />
    </Card>
  );
}
