import { useEffect, useState, type ReactNode } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Layout, LayoutContent, LayoutHeader, LayoutPanel } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { HStack, StackItem, VStack } from '@astryxdesign/core/Stack';
import { Token } from '@astryxdesign/core/Token';
import { Toolbar } from '@astryxdesign/core/Toolbar';
import {
  ArrowLeft, Bell, ChevronRight, HardDrive, LayoutList, MonitorSmartphone, Smartphone, Sparkles,
} from 'lucide-react';
import type { Device, TaskCatalogEntry } from '../api/types';
import { PanelHeader } from '../components/Panel';
import { AstryxZhCnProvider } from '../i18n/zhCn';
import { StudioView } from './StudioView';
import { DevicePreferences, type PreferenceGroup } from './settings/DevicePreferences';
import { DeviceSettings, DeviceRemovalConfirm, useDeviceManagement } from './settings/DeviceSettings';
import { NotificationSettingsPage, useNotifications } from './settings/NotificationSettingsPage';
import { LanSettings, useLanPairing } from './settings/LanSettings';
import { StorageSettings, useStoragePolicy } from './settings/StorageSettings';

type SettingsGroupKey = 'devices' | PreferenceGroup | 'notify' | 'lan' | 'storage' | 'studio';

const SETTINGS_GROUPS: Array<{ key: SettingsGroupKey; label: string; icon: ReactNode }> = [
  { key: 'devices', label: '模拟器', icon: <MonitorSmartphone size={16} aria-hidden="true" /> },
  { key: 'prefs', label: '任务配置', icon: <Sparkles size={16} aria-hidden="true" /> },
  { key: 'roster', label: '队伍预设', icon: <LayoutList size={16} aria-hidden="true" /> },
  { key: 'notify', label: '消息推送', icon: <Bell size={16} aria-hidden="true" /> },
  { key: 'lan', label: '手机遥控', icon: <Smartphone size={16} aria-hidden="true" /> },
  { key: 'studio', label: '识别标定与活动包', icon: <MonitorSmartphone size={16} aria-hidden="true" /> },
  { key: 'storage', label: '存储与反馈', icon: <HardDrive size={16} aria-hidden="true" /> },
];

export interface SettingsViewProps {
  onDirtyChange?: (dirty: boolean) => void;
  devices: Device[];
  selectedDeviceId: string;
  tasks: TaskCatalogEntry[];
  canAdmin: boolean;
  remote: boolean;
  isPhone: boolean;
  rosterSyncBusy: boolean;
  notificationsRevision?: number;
  importedTaskConfigsRevision?: number;
  onRefresh: () => Promise<void>;
  onSelectDevice: (deviceId: string) => void;
  onRunRosterSync: (deviceId: string, accountId?: string) => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function SettingsView({
  devices,
  selectedDeviceId,
  tasks,
  canAdmin,
  remote,
  isPhone,
  rosterSyncBusy,
  notificationsRevision = 0,
  importedTaskConfigsRevision = 0,
  onDirtyChange,
  onRefresh,
  onSelectDevice,
  onRunRosterSync,
  onNotify,
}: SettingsViewProps) {
  const activeDevice = devices.find((d) => d.id === selectedDeviceId) ?? devices[0] ?? null;
  const barrierCardTypes = tasks.find((t) => t.key === 'barrier_card')?.card_types;

  const [activeGroup, setActiveGroup] = useState<SettingsGroupKey>('devices');
  const [mobileView, setMobileView] = useState<'nav' | 'detail'>('nav');
  const [dirtyPrefGroups, setDirtyPrefGroups] = useState<{ prefs: boolean; roster: boolean }>({
    prefs: false,
    roster: false,
  });

  const canManageLocalSettings = canAdmin && !remote;
  const groups = SETTINGS_GROUPS.filter((g) => canManageLocalSettings || (g.key !== 'notify' && g.key !== 'lan' && g.key !== 'studio'));
  const groupAllowed = groups.some((g) => g.key === activeGroup);
  const group: SettingsGroupKey = groupAllowed ? activeGroup : 'devices';
  const effectiveMobileView = groupAllowed ? mobileView : 'nav';

  useEffect(() => {
    if (!groupAllowed) {
      setActiveGroup('devices');
      setMobileView('nav');
    }
  }, [groupAllowed]);

  const selectGroup = (key: SettingsGroupKey) => {
    setActiveGroup(key);
    if (isPhone) setMobileView('detail');
  };

  const isGroupDirty = (key: SettingsGroupKey) =>
    (key === 'prefs' && dirtyPrefGroups.prefs)
    || (key === 'roster' && dirtyPrefGroups.roster)
    || (key === 'notify' && notifications.notifDirty);
  const detailVisible = !isPhone || effectiveMobileView === 'detail';
  const prefGroup: PreferenceGroup | null = detailVisible && (group === 'prefs' || group === 'roster') ? group : null;

  const management = useDeviceManagement({ visible: detailVisible && group === 'devices', canManageLocalSettings, onRefresh, onNotify });
  const notifications = useNotifications({ canManageLocalSettings, notificationsRevision, onNotify });
  const pairing = useLanPairing({ canManageLocalSettings, onNotify });
  const storage = useStoragePolicy({ canAdmin, onNotify });
  useEffect(() => {
    onDirtyChange?.(dirtyPrefGroups.prefs || dirtyPrefGroups.roster || notifications.notifDirty);
    return () => onDirtyChange?.(false);
  }, [dirtyPrefGroups.prefs, dirtyPrefGroups.roster, notifications.notifDirty, onDirtyChange]);

  const remoteBanner = !canAdmin ? (
    <Banner
      status="info"
      container="card"
      collapsible={false}
      title="当前为手机遥控模式"
      description="模拟器管理和本机参数修改请在电脑端操作。"
    />
  ) : null;

  const devicePreferencesNode = (
    <DevicePreferences
      key={JSON.stringify([activeDevice?.id, activeDevice?.config_file, importedTaskConfigsRevision])}
      device={activeDevice}
      tasks={tasks}
      barrierCardTypes={barrierCardTypes}
      canAdmin={canAdmin}
      isPhone={isPhone}
      group={prefGroup}
      onNotify={onNotify}
      onRunRosterSync={onRunRosterSync}
      rosterSyncBusy={rosterSyncBusy}
      onDirtyGroupsChange={setDirtyPrefGroups}
    />
  );

  const content = (
    <>
      {remoteBanner}
      {detailVisible && group === 'devices' && (
        <DeviceSettings model={management} activeDevice={activeDevice} devices={devices} canAdmin={canAdmin}
          canManageLocalSettings={canManageLocalSettings} isPhone={isPhone}
          onRefresh={onRefresh} onNotify={onNotify} onSelectDevice={onSelectDevice} />
      )}
      {devicePreferencesNode}
      {detailVisible && group === 'notify' && canManageLocalSettings && <NotificationSettingsPage model={notifications} tasks={tasks} isPhone={isPhone} />}
      {detailVisible && group === 'lan' && canManageLocalSettings && <LanSettings model={pairing} devices={devices} isPhone={isPhone} />}
      {detailVisible && group === 'storage' && (
        <StorageSettings model={storage} activeDevice={activeDevice} devices={devices} canAdmin={canAdmin}
          canManageLocalSettings={canManageLocalSettings} isPhone={isPhone} onRefresh={onRefresh} onNotify={onNotify} />
      )}
      {detailVisible && group === 'studio' && canManageLocalSettings && <StudioView key={activeDevice?.id} device={activeDevice} isPhone={isPhone} />}
    </>
  );

  return (
    <AstryxZhCnProvider>
      <div className="yys-content-column" data-testid="settings-view">
        {isPhone ? (
          <VStack gap={effectiveMobileView === 'detail' ? 2 : 3}>
            {effectiveMobileView === 'detail' && (
              <Toolbar
                label="设置详情导航"
                size="sm"
                startContent={
                  <Button
                    label="返回设置"
                    variant="ghost"
                    size="sm"
                    icon={<ArrowLeft size={16} />}
                    onClick={() => setMobileView('nav')}
                  />
                }
                endContent={isGroupDirty(group) ? <Token size="sm" color="blue" label="未保存" /> : undefined}
              />
            )}

            {content}
            {effectiveMobileView === 'nav' && (
              <Card padding={0} className="yys-settings-card-shell">
                <Layout
                  height="auto"
                  defaultHasDividers
                  header={
                    <LayoutHeader padding={4}>
                      <PanelHeader title="设置" level={1} />
                    </LayoutHeader>
                  }
                  content={
                    <LayoutContent padding={4} isScrollable={false} role="navigation" label="设置分组">
                      <List density="balanced" hasDividers edge="flush">
                        {groups.map((g) => (
                          <ListItem
                            key={g.key}
                            label={g.label}
                            startContent={g.icon}
                            isSelected={false}
                            endContent={
                              <HStack gap={1.5} align="center">
                                {isGroupDirty(g.key) && <Token size="sm" color="blue" label="未保存" />}
                                <ChevronRight size={15} className="yys-muted" aria-hidden="true" />
                              </HStack>
                            }
                            onClick={() => selectGroup(g.key)}
                          />
                        ))}
                      </List>
                    </LayoutContent>
                  }
                />
              </Card>
            )}
          </VStack>
        ) : (
          <Layout
            height="auto"
            padding={0}
            start={
              <LayoutPanel
                role="navigation"
                label="设置分组"
                width="clamp(10rem, 18vw, 13.75rem)"
                padding={0}
                isScrollable={false}
                className="yys-settings-nav-panel"
              >
                <VStack gap={1} className="yys-settings-nav-sticky">
                  {groups.map((g) => {
                    const isSelected = group === g.key;
                    return (
                      <HStack key={g.key} gap={1.5} align="center">
                        <StackItem size="fill">
                          <Button
                            label={g.label}
                            icon={g.icon}
                            variant={isSelected ? 'secondary' : 'ghost'}
                            width="100%"
                            aria-current={isSelected ? 'page' : undefined}
                            style={{ justifyContent: 'flex-start' }}
                            onClick={() => selectGroup(g.key)}
                          />
                        </StackItem>
                        {isGroupDirty(g.key) && <Token size="sm" color="blue" label="未保存" />}
                      </HStack>
                    );
                  })}
                </VStack>
              </LayoutPanel>
            }
            content={
              <LayoutContent padding={0} isScrollable={false}>
                <VStack gap={3}>
                  {content}
                </VStack>
              </LayoutContent>
            }
          />
        )}
        <DeviceRemovalConfirm model={management} onNotify={onNotify} onRefresh={onRefresh} />
      </div>
    </AstryxZhCnProvider>
  );
}

export default SettingsView;
