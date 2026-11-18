import { Suspense, lazy, useLayoutEffect, useRef, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Selector } from '@astryxdesign/core/Selector';
import { Tab, TabList } from '@astryxdesign/core/TabList';
import type { ThemeMode } from '@astryxdesign/core/theme';
import type { Device, TaskCatalogEntry, UiConfig } from '../api/types';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { ConfigEditorView } from './ConfigEditorView';
import { DevicesDiscoveryView } from './DevicesDiscoveryView';
import { GuideSettingsTab } from './GuideSettingsTab';

const LazyLanAccessTab = lazy(() => import('./LanAccessTab'));
const LazyStorageTab = lazy(() => import('./StorageTab'));
const LazyNotificationsTab = lazy(() => import('./NotificationsTab'));

export type SettingsTabKey = 'devices' | 'config' | 'guide' | 'notifications' | 'lan' | 'storage' | 'about';

const SETTINGS_TABS: { value: SettingsTabKey; label: string }[] = [
  { value: 'devices', label: '设备' },
  { value: 'config', label: '配置' },
  { value: 'notifications', label: '消息推送' },
  { value: 'guide', label: '引导与提示' },
  { value: 'lan', label: '手机访问' },
  { value: 'storage', label: '存储' },
  { value: 'about', label: '关于' },
];

export interface SettingsViewProps {
  active?: boolean;
  hasConfigDraft?: boolean;
  onConfigDraftChange?: (hasDraft: boolean) => void;
  initialTab?: SettingsTabKey;
  devices: Device[];
  selectedDeviceId?: string;
  tasks: TaskCatalogEntry[];
  uiConfig: UiConfig;
  wsConnected: boolean;
  canAdmin?: boolean;
  remote?: boolean;
  themeMode?: ThemeMode;
  onToggleTheme?: () => void;
  onRefresh: () => Promise<void>;
  onOpenDeviceOnHome: (deviceId: string) => void;
  onUiConfigSaved: (next: UiConfig) => void;
  onReopenGuide: () => void;
  onResetTips: () => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function SettingsView({
  active = true,
  hasConfigDraft = false,
  onConfigDraftChange,
  initialTab = 'devices',
  devices,
  selectedDeviceId,
  tasks,
  uiConfig,
  wsConnected,
  canAdmin = true,
  remote = false,
  themeMode = 'light',
  onToggleTheme,
  onRefresh,
  onOpenDeviceOnHome,
  onUiConfigSaved,
  onReopenGuide,
  onResetTips,
  onNotify,
}: SettingsViewProps) {
  const { isPhone } = useBreakpoint();
  const canConfigureNotifications = canAdmin && !remote;
  const availableTabs = SETTINGS_TABS.filter(({ value }) => (
    (value !== 'lan' || !remote) && (value !== 'notifications' || canConfigureNotifications)
  ));
  const [selectedTab, setTab] = useState<SettingsTabKey>(
    availableTabs.some(({ value }) => value === initialTab) ? initialTab : 'devices',
  );
  const [notificationHasDraft, setNotificationHasDraft] = useState(false);
  const phoneCategories = useRef<HTMLDivElement>(null);
  const scrollAfterCategoryChange = useRef(false);
  const tab = active ? (availableTabs.some(({ value }) => value === selectedTab) ? selectedTab : 'devices') : undefined;
  const selectTab = (next: string) => {
    if (next === tab) return;
    scrollAfterCategoryChange.current = isPhone;
    setTab(next as SettingsTabKey);
  };

  useLayoutEffect(() => {
    if (!scrollAfterCategoryChange.current) return;
    scrollAfterCategoryChange.current = false;
    const scroller = phoneCategories.current?.closest<HTMLElement>('#astryx-app-shell-main');
    if (scroller) scroller.scrollTop = 0;
  }, [tab]);

  return (
    <div className={active ? 'console-page' : undefined} data-testid="settings-view" hidden={!active}>
      {tab && (
        <>
          <div className="console-section-header settings-heading">
            <div>
              <h2 className="console-title">设置</h2>
            </div>
          </div>

          {isPhone ? (
            <div className="mobile-control-dock settings-category-dock" ref={phoneCategories}>
              <Selector label="设置分类" size="lg" width="100%" presentation="bottom-sheet"
                options={availableTabs} value={tab} onChange={selectTab}
                renderOption={(option) => (
                  <span className="phone-selector-option-label settings-category-option">
                    {option.label}
                    {option.value === 'config' && hasConfigDraft && <small className="console-muted">未保存</small>}
                  </span>
                )} />
            </div>
          ) : (
            <TabList value={tab} onChange={selectTab} overflow="scroll" hasDivider>
              {availableTabs.map(({ value, label }) => <Tab key={value} value={value} label={label} />)}
            </TabList>
          )}
        </>
      )}

      {tab === 'devices' && (
        <DevicesDiscoveryView
          devices={devices}
          canAdmin={canAdmin}
          onRefresh={onRefresh}
          onOpenWorkspace={onOpenDeviceOnHome}
          onNotify={onNotify}
        />
      )}

      {(tab === 'config' || (canAdmin && hasConfigDraft)) && (
        <ConfigEditorView key={canAdmin ? 'editable' : 'read-only'} active={tab === 'config'}
          onDraftChange={onConfigDraftChange} devices={devices} selectedDeviceId={selectedDeviceId} canAdmin={canAdmin} onNotify={onNotify}
          barrierCardTypes={tasks.find((task) => task.key === 'barrier_card')?.card_types} />
      )}

      {tab === 'guide' && (
        <GuideSettingsTab
          uiConfig={uiConfig}
          tasks={tasks}
          canAdmin={canAdmin}
          onUiConfigSaved={onUiConfigSaved}
          onReopenGuide={onReopenGuide}
          onResetTips={onResetTips}
          onNotify={onNotify}
        />
      )}

      {canConfigureNotifications && (tab === 'notifications' || notificationHasDraft) && (
        <Suspense fallback={<Card padding={4}><span className="console-muted">正在加载消息推送设置…</span></Card>}>
          <LazyNotificationsTab active={tab === 'notifications'} onDraftChange={setNotificationHasDraft} />
        </Suspense>
      )}

      {tab === 'lan' && !remote && (
        <Suspense
          fallback={
            <Card padding={4}>
              <div className="console-muted">正在加载手机访问设置…</div>
            </Card>
          }
        >
          <LazyLanAccessTab onNotify={onNotify} />
        </Suspense>
      )}

      {tab === 'storage' && (
        <Suspense
          fallback={
            <Card padding={4}>
              <div className="console-muted">正在统计占用空间…</div>
            </Card>
          }
        >
          <LazyStorageTab canAdmin={canAdmin} onNotify={onNotify} />
        </Suspense>
      )}

      {tab === 'about' && (
        <Card padding={5} data-testid="settings-about-card">
          <div className="console-col" style={{ gap: 12 }}>
            <h3 className="panel-title">关于 YYS-MaaPlus 本地控制台</h3>
            <p className="console-muted">
              {remote
                ? '当前通过局域网配对访问电脑端控制台，支持操控任务与查看画面日志；本机敏感配置请在电脑上操作。'
                : '控制台通过本地 ADB 操作模拟器。启用消息推送后，任务摘要会发送给所选的推送服务。'}
            </p>
            <div className="about-info-grid">
              <div className="about-info-row">
                <span className="console-muted">实时连接状态</span>
                <strong>{wsConnected ? '已连接' : '连接中 / 重试中'}</strong>
              </div>
              <div className="about-info-row">
                <span className="console-muted">访问权限</span>
                <strong>{canAdmin ? '电脑本机（完整权限）' : '手机遥控（运维控制）'}</strong>
              </div>
              <div className="about-info-row">
                <span className="console-muted">界面偏好保存位置</span>
                <span className="console-mono">.maaplus/console/ui.json</span>
              </div>
              <div className="about-info-row">
                <span className="console-muted">配置安全机制</span>
                <span>保存前自动检验并生成备份文件（.bak）</span>
              </div>
            </div>
            <div className="console-row">
              <Button
                label="重新查看新手引导"
                variant="secondary"
                size="sm"
                onClick={onReopenGuide}
              />
              {onToggleTheme && (
                <Button
                  label={themeMode === 'dark' ? '切换浅色主题' : '切换深色主题'}
                  variant="ghost"
                  size="sm"
                  onClick={onToggleTheme}
                />
              )}
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}

export default SettingsView;
