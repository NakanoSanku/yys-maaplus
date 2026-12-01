import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Spinner } from '@astryxdesign/core/Spinner';
import { TextInput } from '@astryxdesign/core/TextInput';
import { ChevronDown, ChevronRight, MonitorSmartphone, PlugZap, RefreshCw } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { Device, DiscoveredAliasGroup } from '../api/types';
import { formatActionableError } from '../utils/labels';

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
      <div className="yys-connect-card" data-testid="device-connect-card">
        <div className="yys-connect-hero">
          <div className="yys-connect-icon"><MonitorSmartphone size={28} /></div>
          <h2>还没有连接模拟器</h2>
          <p className="yys-muted">请在电脑端打开控制台并连接模拟器，手机端会自动同步。</p>
        </div>
      </div>
    );
  }

  return (
    <div className={`yys-connect-card${compact ? ' is-compact' : ''}`} data-testid="device-connect-card">
      {!compact && (
        <div className="yys-connect-hero">
          <div className="yys-connect-icon"><MonitorSmartphone size={28} /></div>
          <h2>连接你的模拟器</h2>
          <p className="yys-muted">打开 MuMu / 雷电模拟器并进入游戏，点一下即可开始自动挂机</p>
        </div>
      )}

      <div className="yys-connect-toolbar">
        <span className="yys-connect-label">
          {scanning ? '正在搜索本机模拟器…' : groups.length > 0 ? `发现 ${groups.length} 台可用模拟器` : '自动检测本机模拟器'}
        </span>
        <Button
          label={scanning ? '搜索中…' : '重新搜索'}
          size="sm"
          variant="secondary"
          icon={<RefreshCw size={14} />}
          isDisabled={scanning || Boolean(connectingKey)}
          onClick={() => void scan()}
        />
      </div>

      {scanError && <p className="yys-inline-error" role="alert">{scanError}</p>}

      {scanning && groups.length === 0 ? (
        <div className="yys-connect-loading" role="status">
          <Spinner size="sm" />
          <span>正在自动检测模拟器端口…</span>
        </div>
      ) : groups.length > 0 ? (
        <div className="yys-connect-list">
          {groups.map((grp, idx) => {
            const addr = grp.selected_address || grp.addresses[0] || '';
            const name = suggestName(grp, idx);
            const alreadyAdded = devices.some(
              (d) => (grp.identity && d.identity === grp.identity) || grp.addresses.includes(d.serial),
            );
            const key = grp.identity || addr;
            return (
              <div key={key} className="yys-discovered-row">
                <div className="yys-discovered-info">
                  <strong>{name}</strong>
                  <span className="yys-muted yys-mono">{addr}</span>
                </div>
                <Button
                  label={alreadyAdded ? '已连接' : connectingKey === key ? '连接中…' : '一键连接'}
                  variant={alreadyAdded ? 'secondary' : 'primary'}
                  size="sm"
                  icon={!alreadyAdded ? <PlugZap size={15} /> : undefined}
                  isDisabled={alreadyAdded || !addr || Boolean(connectingKey)}
                  onClick={() =>
                    void connect(key, {
                      name,
                      serial: addr,
                      adb_path: grp.adb_path,
                      identity: grp.identity,
                    })
                  }
                />
              </div>
            );
          })}
        </div>
      ) : scanned ? (
        <div className="yys-connect-empty">
          未检测到在线模拟器。请确认模拟器已启动并开启 ADB 调试，然后点「重新搜索」。
        </div>
      ) : null}

      <div className="yys-manual-wrap">
        <button
          type="button"
          className="yys-text-toggle"
          aria-expanded={manualOpen}
          onClick={() => setManualOpen((v) => !v)}
        >
          {manualOpen ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
          <span>没搜到？手动输入端口地址</span>
        </button>
        {manualOpen && (
          <form className="yys-manual-form" onSubmit={handleManualSubmit}>
            <TextInput
              label="连接地址"
              placeholder="如 127.0.0.1:16384"
              value={manualSerial}
              isDisabled={Boolean(connectingKey)}
              onChange={setManualSerial}
            />
            <TextInput
              label="名称（可选）"
              placeholder="如 大号 MuMu"
              value={manualName}
              isDisabled={Boolean(connectingKey)}
              onChange={setManualName}
            />
            <Button
              type="submit"
              label={connectingKey === 'manual' ? '连接中…' : '连接'}
              variant="primary"
              isDisabled={!manualSerial.trim() || Boolean(connectingKey)}
            />
          </form>
        )}
      </div>
    </div>
  );
}
