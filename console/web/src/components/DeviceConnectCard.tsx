import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { List, ListItem } from '@astryxdesign/core/List';
import { VStack } from '@astryxdesign/core/Stack';
import { TextInput } from '@astryxdesign/core/TextInput';
import { ChevronDown, ChevronRight, MonitorSmartphone, PlugZap, RefreshCw } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { Device, DiscoveredAliasGroup } from '../api/types';
import { formatActionableError } from '../utils/labels';
import { InlineError, LoadingState, PanelHeader } from './Panel';

export interface DeviceConnectCardProps {
  devices: Device[];
  canAdmin: boolean;
  autoScan?: boolean;
  compact?: boolean;
  onConnected: (deviceId?: string) => Promise<void> | void;
  onNotify: (msg: string, isError?: boolean) => void;
}

function suggestName(group: DiscoveredAliasGroup, index: number): string {
  const model = (group.model || '').trim();
  if (model) return index === 0 ? model : `${model} #${index + 1}`;
  return index === 0 ? '我的模拟器' : `模拟器 #${index + 1}`;
}

export function DeviceConnectCard({
  devices,
  canAdmin,
  autoScan = true,
  compact = false,
  onConnected,
  onNotify,
}: DeviceConnectCardProps) {
  const [scanning, setScanning] = useState(false);
  const [scanned, setScanned] = useState(false);
  const [groups, setGroups] = useState<DiscoveredAliasGroup[]>([]);
  const [connectingKey, setConnectingKey] = useState('');
  const [scanError, setScanError] = useState('');
  const [manualOpen, setManualOpen] = useState(false);
  const [manualSerial, setManualSerial] = useState('');
  const [manualName, setManualName] = useState('');

  const scan = useCallback(async () => {
    if (!canAdmin) return;
    setScanning(true);
    setScanError('');
    try {
      const res = await consoleApi.discoverDevices('adb');
      setGroups(res.groups ?? []);
    } catch (err) {
      setGroups([]);
      setScanError(formatActionableError(err, '扫描模拟器失败，请确认模拟器已开启。'));
    } finally {
      setScanning(false);
      setScanned(true);
    }
  }, [canAdmin]);

  useEffect(() => {
    if (autoScan && canAdmin && !scanned && !scanning) {
      void scan();
    }
  }, [autoScan, canAdmin, scanned, scanning, scan]);

  const ensureConfigReady = async () => {
    if (typeof consoleApi.createConfigFromExample !== 'function') return;
    try {
      await consoleApi.createConfigFromExample('config.toml');
    } catch {
      // Ignore if config.toml already exists or endpoint is unavailable in tests.
    }
  };

  const connect = async (
    key: string,
    payload: { name: string; serial: string; adb_path?: string; identity?: string },
  ) => {
    const serial = payload.serial.trim();
    if (!serial || connectingKey) return;
    setConnectingKey(key);
    try {
      await ensureConfigReady();
      const created = await consoleApi.addDevice({
        name: payload.name.trim() || serial,
        serial,
        adb_path: payload.adb_path || 'adb',
        config_file: 'config.toml',
        enabled: true,
        safe_mode: false,
        ...(payload.identity ? { identity: payload.identity } : {}),
      });
      onNotify(`已连接「${created.name}」`);
      setManualSerial('');
      setManualName('');
      await onConnected(created.id);
    } catch (err) {
      onNotify(formatActionableError(err, '连接模拟器失败'), true);
    } finally {
      setConnectingKey('');
    }
  };

  const handleManualSubmit = (e: FormEvent) => {
    e.preventDefault();
    void connect('manual', {
      name: manualName.trim() || '我的模拟器',
      serial: manualSerial,
    });
  };

  if (!canAdmin) {
    return (
      <Card padding={4} width="100%" data-testid="device-connect-card">
        <EmptyState title="还没有连接模拟器" icon={<MonitorSmartphone size={20} />}
          description="请在电脑端打开控制台并连接模拟器，手机端会自动同步。" isCompact />
      </Card>
    );
  }

  return (
    <Card padding={4} width="100%" variant={compact ? 'muted' : 'default'} data-testid="device-connect-card">
      <VStack gap={3}>
        <PanelHeader
          title={compact ? '搜索模拟器' : '连接模拟器'}
          level={compact ? 3 : 2}
          icon={<MonitorSmartphone />}
          description={groups.length > 0 ? `发现 ${groups.length} 台模拟器`
            : !compact && !scanned && !scanning ? '打开 MuMu 或雷电模拟器并进入游戏。' : undefined}
          actions={<Button label="重新搜索" size="sm" variant="secondary"
            icon={<RefreshCw size={16} />} isLoading={scanning} isDisabled={Boolean(connectingKey)}
            onClick={() => void scan()} />}
        />

        {scanError ? <InlineError title={scanError} /> : scanning && groups.length === 0 ? (
          <LoadingState>正在搜索本机模拟器…</LoadingState>
        ) : groups.length > 0 ? (
          <List edge="flush" hasDividers aria-label="检测到的模拟器">
            {groups.map((grp, idx) => {
              const addr = grp.selected_address || grp.addresses[0] || '';
              const name = suggestName(grp, idx);
              const alreadyAdded = devices.some(
                (d) => (grp.identity && d.identity === grp.identity) || grp.addresses.includes(d.serial),
              );
              const key = grp.identity || addr;
              return (
                <ListItem key={key} label={name} description={addr} align="center"
                  endContent={<Button
                    label={alreadyAdded ? '已连接' : '一键连接'}
                    variant="secondary"
                    size="sm"
                    icon={!alreadyAdded ? <PlugZap size={16} /> : undefined}
                    isLoading={connectingKey === key}
                    isDisabled={alreadyAdded || !addr || Boolean(connectingKey)}
                    onClick={() => void connect(key, { name, serial: addr, adb_path: grp.adb_path, identity: grp.identity })}
                  />}
                />
              );
            })}
          </List>
        ) : scanned ? (
          <EmptyState title="未检测到在线模拟器" icon={<MonitorSmartphone size={20} />}
            description="请启动模拟器并开启 ADB 调试，再重新搜索。" isCompact />
        ) : null}

        <div className="yys-manual-wrap">
          <Button label="手动输入端口地址" size="sm" variant="ghost" aria-expanded={manualOpen}
            icon={manualOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
            onClick={() => setManualOpen((v) => !v)} />
          {manualOpen && (
            <form onSubmit={handleManualSubmit}>
              <FormLayout>
                <div className="yys-form-columns">
                  <TextInput label="连接地址" placeholder="如 127.0.0.1:16384" width="100%"
                    value={manualSerial} isDisabled={Boolean(connectingKey)} onChange={setManualSerial} />
                  <TextInput label="名称（选填）" placeholder="如 大号 MuMu" width="100%"
                    value={manualName} isDisabled={Boolean(connectingKey)} onChange={setManualName} />
                </div>
                <div className="yys-footer-actions">
                  <Button type="submit" label="连接" variant="primary" isLoading={connectingKey === 'manual'}
                    isDisabled={!manualSerial.trim() || Boolean(connectingKey)} />
                </div>
              </FormLayout>
            </form>
          )}
        </div>
      </VStack>
    </Card>
  );
}
