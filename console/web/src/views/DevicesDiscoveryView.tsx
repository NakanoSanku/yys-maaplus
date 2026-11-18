import { useState } from 'react';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { Table, pixel, proportional, type TableColumn } from '@astryxdesign/core/Table';
import { TextInput } from '@astryxdesign/core/TextInput';
import { consoleApi } from '../api/client';
import type { Device, DiscoveredAliasGroup } from '../api/types';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { deviceStateMeta } from '../utils/labels';

type DeviceRow = Device & Record<string, unknown>;

export interface DevicesDiscoveryViewProps {
  devices: Device[];
  canAdmin?: boolean;
  onRefresh: () => Promise<void>;
  onOpenWorkspace: (deviceId: string) => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function DevicesDiscoveryView({
  devices,
  canAdmin = true,
  onRefresh,
  onOpenWorkspace,
  onNotify,
}: DevicesDiscoveryViewProps) {
  const { isPhone } = useBreakpoint();
  const [deviceSearch, setDeviceSearch] = useState('');
  const query = isPhone ? deviceSearch.trim().toLowerCase() : '';
  const visibleDevices = query ? devices.filter((device) =>
    [device.name, device.serial, device.config_file || 'config.toml'].some((text) => text.toLowerCase().includes(query)),
  ) : devices;
  const [adbPathInput, setAdbPathInput] = useState('adb');
  const [scanOpen, setScanOpen] = useState(false);
  const [discovering, setDiscovering] = useState(false);
  const [groups, setGroups] = useState<DiscoveredAliasGroup[] | null>(null);
  const [selectedAlias, setSelectedAlias] = useState<Record<string, string>>({});
  const [discoveryNames, setDiscoveryNames] = useState<Record<string, string>>({});

  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formName, setFormName] = useState('');
  const [formSerial, setFormSerial] = useState('');
  const [formAdbPath, setFormAdbPath] = useState('adb');
  const [formConfigFile, setFormConfigFile] = useState('config.toml');
  const [formEnabled, setFormEnabled] = useState(true);
  const [formSafeMode, setFormSafeMode] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<Device | null>(null);

  const openAddDialog = () => {
    setEditingId(null);
    setFormName('');
    setFormSerial('');
    setFormAdbPath('adb');
    setFormConfigFile('config.toml');
    setFormEnabled(true);
    setFormSafeMode(false);
    setFormOpen(true);
  };

  const openEditDialog = (dev: Device) => {
    setEditingId(dev.id);
    setFormName(dev.name);
    setFormSerial(dev.serial);
    setFormAdbPath(dev.adb_path || 'adb');
    setFormConfigFile(dev.config_file || 'config.toml');
    setFormEnabled(dev.enabled);
    setFormSafeMode(dev.safe_mode);
    setFormOpen(true);
  };

  const handleSaveDevice = async () => {
    if (!formSerial.trim()) {
      onNotify('请输入设备地址 (serial)', true);
      return;
    }
    try {
      if (editingId) {
        await consoleApi.updateDevice(editingId, {
          name: formName.trim() || formSerial.trim(),
          serial: formSerial.trim(),
          adb_path: formAdbPath.trim() || 'adb',
          config_file: formConfigFile.trim() || 'config.toml',
          enabled: formEnabled,
          safe_mode: formSafeMode,
        });
        onNotify('设备配置已更新');
      } else {
        await consoleApi.addDevice({
          name: formName.trim() || formSerial.trim(),
          serial: formSerial.trim(),
          adb_path: formAdbPath.trim() || 'adb',
          config_file: formConfigFile.trim() || 'config.toml',
          enabled: formEnabled,
          safe_mode: formSafeMode,
        });
        onNotify('设备已添加');
      }
      setFormOpen(false);
      await onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '保存失败', true);
    }
  };

  const handleDiscover = async () => {
    if (discovering) return;
    setDiscovering(true);
    try {
      const res = await consoleApi.discoverDevices(adbPathInput.trim() || 'adb');
      setGroups(res.groups);
      const nextAlias: Record<string, string> = {};
      const nextNames: Record<string, string> = {};
      res.groups.forEach((grp, idx) => {
        nextAlias[grp.identity] = grp.selected_address || grp.addresses[0] || '';
        nextNames[grp.identity] = grp.model
          ? `${grp.model} #${idx + 1}`
          : `模拟器 #${idx + 1}`;
      });
      setSelectedAlias(nextAlias);
      setDiscoveryNames(nextNames);
      if (!isPhone) onNotify(`发现 ${res.groups.length} 组物理设备实例`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'ADB 发现失败', true);
    } finally {
      setDiscovering(false);
    }
  };

  const handleAdoptGroup = async (grp: DiscoveredAliasGroup) => {
    const addr = selectedAlias[grp.identity] || grp.selected_address || grp.addresses[0];
    const name = discoveryNames[grp.identity]?.trim() || addr;
    try {
      await consoleApi.addDevice({
        name,
        serial: addr,
        adb_path: grp.adb_path || 'adb',
        identity: grp.identity,
      });
      onNotify(`已添加设备「${name}」(${addr})`);
      await onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '添加失败', true);
    }
  };

  const columns: TableColumn<DeviceRow>[] = [
    {
      key: 'name',
      header: '设备名称',
      width: proportional(1.4, { minWidth: 130 }),
      renderCell: (row) => (
        <div className="console-col" style={{ gap: 2 }}>
          <strong>{row.name}</strong>
          <span className="console-mono console-muted">{row.config_file}</span>
        </div>
      ),
    },
    {
      key: 'serial',
      header: '连接地址',
      width: proportional(1.6, { minWidth: 150 }),
      renderCell: (row) => (
        <div className="console-col" style={{ gap: 2 }}>
          <span className="console-mono">{row.serial}</span>
          {row.identity && (
            <span className="console-mono console-muted">识别码: {row.identity}</span>
          )}
        </div>
      ),
    },
    {
      key: 'flags',
      header: '状态选项',
      width: pixel(170),
      renderCell: (row) => (
        <div className="console-row">
          <Badge label={row.enabled ? '启用' : '停用'} variant={row.enabled ? 'success' : 'neutral'} />
          {row.safe_mode && <Badge label="安全试运行" variant="info" />}
        </div>
      ),
    },
    {
      key: 'actions',
      header: '操作',
      width: pixel(210),
      align: 'end',
      renderCell: (row) => (
        <div className="console-row" style={{ justifyContent: 'flex-end' }}>
          <Button label="查看控制" size="sm" variant="secondary" onClick={() => onOpenWorkspace(row.id)} />
          <Button isDisabled={!canAdmin} label="编辑" size="sm" variant="ghost" onClick={() => openEditDialog(row)} />
          <Button
            label="删除"
            isDisabled={!canAdmin}
            size="sm"
            variant="ghost"
            onClick={() => setDeleteTarget(row)}
          />
        </div>
      ),
    },
  ];

  const results = groups?.map((group) => ({
    group,
    added: devices.some((device) =>
      (group.identity && device.identity === group.identity) || group.addresses.includes(device.serial),
    ),
  })) ?? [];
  if (isPhone) results.sort((a, b) => Number(a.added) - Number(b.added));

  const discoveryContent = (
    <div className="console-col device-discovery-content">
      <div className="console-row-between">
        {!isPhone && <strong>ADB 自动发现</strong>}
        <div className="console-row device-discovery-controls">
          <TextInput
            label="ADB 可执行路径"
            isLabelHidden={!isPhone}
            size={isPhone ? 'md' : 'sm'}
            placeholder="adb"
            value={adbPathInput}
            isDisabled={discovering}
            onChange={setAdbPathInput}
          />
          <Button
            label={isPhone ? '重新扫描' : '扫描在线设备'}
            variant="secondary"
            size="sm"
            isLoading={discovering}
            onClick={handleDiscover}
          />
        </div>
      </div>

      {results.length ? (
        <div className="console-grid-cards">
          {results.map(({ group: grp, added }) => {
            const chosen = selectedAlias[grp.identity] || grp.selected_address;
            return (
              <Card key={grp.identity} variant="muted" padding={4}>
                <div className="console-col device-discovery-result">
                  <div className="console-row-between">
                    <strong>{grp.model || 'Android 设备'}</strong>
                    <Badge
                      label={added ? '已纳管' : `${grp.addresses.length} 个地址`}
                      variant={added ? 'success' : 'info'}
                    />
                  </div>
                  <div className="console-mono console-muted">设备识别码 {grp.identity}</div>
                  <Selector
                    label="连接地址"
                    options={grp.addresses}
                    value={chosen}
                    width={isPhone ? '100%' : undefined}
                    presentation={isPhone ? 'bottom-sheet' : undefined}
                    renderOption={isPhone ? (option) => (
                      <span className="phone-selector-option-label">{option.label ?? option.value}</span>
                    ) : undefined}
                    onChange={(val) =>
                      setSelectedAlias((prev) => ({ ...prev, [grp.identity]: val }))
                    }
                  />
                  <TextInput
                    label="显示名称"
                    size={isPhone ? 'md' : 'sm'}
                    value={discoveryNames[grp.identity] ?? ''}
                    onChange={(val) =>
                      setDiscoveryNames((prev) => ({ ...prev, [grp.identity]: val }))
                    }
                  />
                  <div className="device-discovery-add">
                    <Button
                      label={added ? '重复添加' : '添加到设备列表'}
                      variant={isPhone && added ? 'secondary' : 'primary'}
                      size="sm"
                      onClick={() => void handleAdoptGroup(grp)}
                    />
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      ) : (
        <div className="console-muted" role="status">
          {discovering
            ? '正在查找在线模拟器…'
            : groups ? '未发现在线设备。确认模拟器已启动并开启 ADB 调试后，可重新扫描。'
              : '扫描会合并指向同一模拟器的多个连接地址。'}
        </div>
      )}
    </div>
  );

  return (
    <div className="console-page">
      <div className="console-section-header">
        <div>
          <h2 className="console-title">设备与发现</h2>
          {!isPhone && <p className="console-subtitle">
            管理模拟器和配置，扫描自动合并同一模拟器的多个地址
          </p>}
        </div>
        {canAdmin && (isPhone ? (
          <div className="device-settings-actions">
            <Button label="扫描设备" variant="primary" size="sm" onClick={() => {
              setScanOpen(true);
              void handleDiscover();
            }} />
            <Button label="手动添加" variant="secondary" size="sm" onClick={openAddDialog} />
          </div>
        ) : (
          <Button label="+ 手动添加设备" variant="primary" size="sm" onClick={openAddDialog} />
        ))}
      </div>

      {!canAdmin && (
        <Banner
          status="info"
          container="card"
          collapsible={false}
          title="设备管理仅限电脑端操作"
          description="请在电脑上扫描、添加或修改设备。"
        />
      )}

        <Card padding={4}>
        <div className="console-col">
          <strong>已配置设备 ({devices.length})</strong>
          {isPhone && (devices.length > 5 || deviceSearch !== '') && (
            <TextInput label="搜索已配置设备" isLabelHidden placeholder="名称、地址或配置文件"
              value={deviceSearch} onChange={setDeviceSearch} hasClear size="lg" enterKeyHint="search"
              controlClassName="device-phone-search-control" />
          )}
          {isPhone ? (
            devices.length === 0 ? (
              <EmptyState
                title="暂无已配置设备"
                description={
                  canAdmin
                      ? '扫描在线设备，或手动填写模拟器的连接地址。'
                    : '请先在电脑端控制台添加或扫描模拟器。'
                }
                isCompact
              />
            ) : visibleDevices.length === 0 ? (
              <EmptyState title="没有匹配的设备" isCompact />
            ) : (
              <div className="mobile-card-list" data-testid="mobile-devices-list">
                {query && <span className="console-muted" role="status">找到 {visibleDevices.length} 台设备</span>}
                {visibleDevices.map((dev) => {
                  const meta = deviceStateMeta(dev);
                  const current = dev.worker?.current_item;
                  return (
                    <article key={dev.id} className="mobile-record-card mobile-device-card" aria-label={dev.name}>
                      <div className="mobile-device-card-title">
                        <strong>{dev.name}</strong>
                        <Badge label={meta.label} variant={meta.badgeVariant} />
                      </div>
                      <div className="console-mono console-muted">{dev.serial}</div>
                      <div className="console-muted">
                        {dev.config_file || 'config.toml'}
                        {dev.safe_mode ? ' · 安全试运行' : ''}
                      </div>
                      {(current || dev.pending_count > 0) && (
                        <div className="mobile-device-activity">
                          {current && <span>当前 {current.task_name}</span>}
                          {dev.pending_count > 0 && <span>待执行 {dev.pending_count} 项</span>}
                        </div>
                      )}
                      {dev.last_error && (
                        <div className="queue-row-error">{dev.last_error}</div>
                      )}
                      <div className="mobile-device-actions">
                        <Button
                          label="进入工作台"
                          size="sm"
                          variant="secondary"
                          onClick={() => onOpenWorkspace(dev.id)}
                        />
                        {canAdmin && (
                          <MoreMenu
                            label={`管理 ${dev.name}`}
                            size="sm"
                            className="touch-target-btn"
                            presentation="bottom-sheet"
                            items={[
                              { label: '编辑设备', onClick: () => openEditDialog(dev) },
                              { label: '删除设备', variant: 'destructive', onClick: () => setDeleteTarget(dev) },
                            ]}
                          />
                        )}
                      </div>
                    </article>
                  );
                })}
              </div>
            )
          ) : (
            <Table<DeviceRow>
              data={devices as DeviceRow[]}
              columns={columns}
              idKey="id"
              density="compact"
              dividers="rows"
              emptyState={
                <EmptyState
                  title="暂无已配置设备"
                  description={canAdmin
                    ? '可通过下方 ADB 自动发现或右上角手动添加模拟器地址。'
                    : '请先在电脑端控制台添加或扫描模拟器。'}
                  isCompact
                />
              }
            />
          )}
        </div>
      </Card>

      {canAdmin && (isPhone ? (
        <Dialog isOpen={scanOpen} onOpenChange={setScanOpen} variant="fullscreen"
          aria-label="发现设备" className="device-discovery-phone">
          <Layout
            header={<DialogHeader title="发现设备" onOpenChange={setScanOpen} />}
            content={<LayoutContent>{discoveryContent}</LayoutContent>}
          />
        </Dialog>
      ) : (
        <Card padding={4}>{discoveryContent}</Card>
      ))}

      <Dialog
        isOpen={formOpen}
        onOpenChange={setFormOpen}
        variant={isPhone ? 'fullscreen' : 'standard'}
        width={isPhone ? undefined : 480}
        purpose="form"
        className={isPhone ? 'device-form-phone' : undefined}
      >
        <Layout
          header={
            <DialogHeader
              title={editingId ? '编辑设备配置' : '手动添加设备'}
              onOpenChange={setFormOpen}
            />
          }
          content={
            <LayoutContent>
              <div className="console-col" style={{ gap: 12 }}>
                <TextInput
                  label="设备名称"
                  placeholder="例如：大号 MuMu"
                  value={formName}
                  onChange={setFormName}
                />
                <TextInput
                  label="ADB 连接地址"
                  placeholder="例如：127.0.0.1:16384"
                  value={formSerial}
                  onChange={setFormSerial}
                />
                <TextInput
                  label="ADB 工具路径"
                  placeholder="adb"
                  value={formAdbPath}
                  onChange={setFormAdbPath}
                />
                <TextInput
                  label="配置文件路径（相对工作区或绝对路径）"
                  placeholder="config.toml"
                  value={formConfigFile}
                  onChange={setFormConfigFile}
                />
                <Switch
                  label="启用设备（参与全局操作与调度）"
                  value={formEnabled}
                  onChange={setFormEnabled}
                />
                <Switch
                  label="安全试运行（每个任务最多 1～3 次，仅用于初次核对）"
                  value={formSafeMode}
                  onChange={setFormSafeMode}
                />
              </div>
            </LayoutContent>
          }
          footer={
            <LayoutFooter hasDivider>
              <div className="dialog-footer-actions">
                <Button label="取消" variant="ghost" onClick={() => setFormOpen(false)} />
                <Button label="保存" variant="primary" onClick={handleSaveDevice} />
              </div>
            </LayoutFooter>
          }
        />
      </Dialog>

      <ResponsiveConfirm
        isOpen={Boolean(deleteTarget)}
        onOpenChange={(open) => {
          if (!open) setDeleteTarget(null);
        }}
        title="确认删除设备"
        description={`将移除设备「${deleteTarget?.name ?? ''}」(${deleteTarget?.serial ?? ''})。正在运行的工作线程将先停止。`}
        cancelLabel="取消"
        actionLabel="确认删除"
        actionVariant="destructive"
        onAction={async () => {
          if (!deleteTarget) return;
          try {
            await consoleApi.deleteDevice(deleteTarget.id);
            setDeleteTarget(null);
            onNotify('设备已删除');
            await onRefresh();
          } catch (err) {
            onNotify(err instanceof Error ? err.message : '删除失败', true);
          }
        }}
      />
    </div>
  );
}
