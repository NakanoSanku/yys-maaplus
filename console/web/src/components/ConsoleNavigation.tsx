import type { ReactNode } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { IconButton } from '@astryxdesign/core/IconButton';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { Selector, type SelectorOptionType } from '@astryxdesign/core/Selector';
import { SideNav, SideNavCollapseButton, SideNavItem } from '@astryxdesign/core/SideNav';
import { Text } from '@astryxdesign/core/Text';
import type { ThemeMode } from '@astryxdesign/core/theme';
import { Tooltip } from '@astryxdesign/core/Tooltip';
import { TopNav } from '@astryxdesign/core/TopNav';
import { CalendarClock, History, Layers, Moon, PlayCircle, Search, Settings, Sun } from 'lucide-react';
import type { Device, QueueItem } from '../api/types';
import type { useFleetActions } from '../hooks/useFleetActions';
import { RunControls } from './RunControls';

export type PageKey = 'home' | 'plans' | 'schedules' | 'history' | 'settings';

export const MANAGE_DEVICES_OPTION = '__manage_devices__';
export const FLEET_OVERVIEW_OPTION = '__fleet_overview__';

export const NAV_ITEMS: Array<{ key: PageKey; label: string; icon: ReactNode }> = [
  { key: 'home', label: '挂机', icon: <PlayCircle size={18} /> },
  { key: 'plans', label: '任务方案', icon: <Layers size={18} /> },
  { key: 'schedules', label: '定时', icon: <CalendarClock size={18} /> },
  { key: 'history', label: '执行记录', icon: <History size={18} /> },
  { key: 'settings', label: '设置', icon: <Settings size={18} /> },
];

interface NavigationProps {
  page: PageKey;
  navigate: (page: PageKey) => void;
}

export function DesktopSideNav({ page, navigate, sideNavCollapsed, setSideNavCollapsed }: NavigationProps & {
  sideNavCollapsed: boolean; setSideNavCollapsed: (collapsed: boolean) => void;
}) {
  const collapseLabel = sideNavCollapsed ? '展开侧栏' : '收起侧栏';
  return (
    <SideNav
      id="primary-navigation"
      aria-label="主导航"
      className="yys-side-nav"
      style={sideNavCollapsed ? undefined : { width: 208 }}
      collapsible={{ isCollapsed: sideNavCollapsed, onCollapsedChange: setSideNavCollapsed, hasButton: false }}
      footer={
        <div className="yys-side-nav-footer">
          <SideNavCollapseButton
            label={collapseLabel}
            aria-controls="primary-navigation"
            aria-expanded={!sideNavCollapsed}
          />
        </div>
      }
    >
      {NAV_ITEMS.map((item) => (
        <SideNavItem
          key={item.key}
          label={item.label}
          icon={item.icon}
          isSelected={page === item.key}
          aria-current={page === item.key ? 'page' : undefined}
          onClick={() => navigate(item.key)}
        />
      ))}
    </SideNav>
  );
}

type FleetActions = ReturnType<typeof useFleetActions>;
interface TopNavProps {
  navigate: NavigationProps['navigate'];
  brandStatus: { label: string; tone: string };
  selectedDevice: Device | null;
  deviceCount: number;
  isPhone: boolean;
  fleetVisible: boolean;
  deviceOptions: SelectorOptionType[];
  openFleet: () => void;
  openDevice: (deviceId: string) => void;
  handleGlobalControl: FleetActions['handleGlobalControl'];
  handleDeviceControl: FleetActions['handleDeviceControl'];
  handleDismissManual: FleetActions['handleDismissManual'];
  selectedQueue: QueueItem[];
  busyDevices: Map<string, number>;
  onOpenPalette: () => void;
  themeMode: ThemeMode;
  onToggleTheme: () => void;
}

export function TopNavBar({ brandStatus, selectedDevice, deviceCount, isPhone, fleetVisible, deviceOptions, navigate,
  openFleet, openDevice, handleGlobalControl, handleDeviceControl, handleDismissManual, selectedQueue, busyDevices,
  onOpenPalette, themeMode, onToggleTheme }: TopNavProps) {
  return (
    <TopNav
      label="设备与运行"
      heading={
        <Tooltip content={brandStatus.label}>
          <span
            className="yys-brand"
            data-tone={brandStatus.tone}
            role="status"
            aria-label={`控制台状态：${brandStatus.label}`}
            tabIndex={0}
          >
            <span className="yys-brand-name">MaaPlus</span>
          </span>
        </Tooltip>
      }
      endContent={
        <div className="yys-topbar-end">
          {selectedDevice && (
            <div className="yys-device-switcher">
              <Selector
                label="切换模拟器"
                isLabelHidden
                size="sm"
                variant="secondary"
                width={isPhone ? (deviceCount > 1 ? '28vw' : 'min(35vw, 8.75rem)') : '13.75rem'}
                placement="below"
                value={fleetVisible ? FLEET_OVERVIEW_OPTION : selectedDevice.id}
                options={deviceOptions}
                renderValue={isPhone ? (option) => (
                  <Text type="inherit" maxLines={1}>{option.value === FLEET_OVERVIEW_OPTION ? '总览' : option.label}</Text>
                ) : undefined}
                onChange={(value) => {
                  if (value === MANAGE_DEVICES_OPTION) navigate('settings');
                  else if (value === FLEET_OVERVIEW_OPTION) openFleet();
                  else openDevice(value);
                }}
              />
              {deviceCount > 1 && (
                <MoreMenu
                  label="全部设备"
                  size="sm"
                  variant="ghost"
                  items={[
                    { label: '全部开始', onClick: () => void handleGlobalControl('start') },
                    { label: '全部暂停', onClick: () => void handleGlobalControl('pause') },
                    { label: '全部继续', onClick: () => void handleGlobalControl('resume') },
                    { label: '全部跳过', onClick: () => void handleGlobalControl('skip') },
                    { label: '全部停止', variant: 'destructive', onClick: () => void handleGlobalControl('stop') },
                  ]}
                />
              )}
            </div>
          )}

          {selectedDevice && !fleetVisible && (
            <RunControls
              device={selectedDevice}
              queue={selectedQueue}
              busy={busyDevices.has(selectedDevice.id)}
              isPhone={isPhone}
              onStart={() => void handleDeviceControl(selectedDevice.id, 'start')}
              onContinueManual={(runId) => void handleDeviceControl(selectedDevice.id, 'start', runId)}
              onDismissManual={(runId) => void handleDismissManual(selectedDevice.id, runId)}
              onPause={() => void handleDeviceControl(selectedDevice.id, 'pause')}
              onResume={() => void handleDeviceControl(selectedDevice.id, 'resume')}
              onStop={() => void handleDeviceControl(selectedDevice.id, 'stop')}
              onSkip={() => void handleDeviceControl(selectedDevice.id, 'skip')}
            />
          )}

          <IconButton
            label="命令面板" tooltip="命令面板（Ctrl+K / ⌘K）" icon={<Search size={16} />}
            size="sm" variant="ghost" onClick={onOpenPalette} aria-keyshortcuts="Control+K Meta+K" />
          <IconButton
            label={themeMode === 'dark' ? '切换浅色外观' : '切换深色外观'}
            tooltip={themeMode === 'dark' ? '浅色外观' : '深色外观'}
            icon={themeMode === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
            size="sm"
            variant="ghost"
            onClick={onToggleTheme}
          />
        </div>
      }
    />
  );
}

export function MobileBottomNav({ page, navigate }: NavigationProps) {
  return <nav className="yys-bottom-navigation" aria-label="主导航">
          {NAV_ITEMS.map((item) => <Button key={item.key} label={item.label}
            aria-current={page === item.key ? 'page' : undefined}
            variant={page === item.key ? 'secondary' : 'ghost'} size="sm" onClick={() => navigate(item.key)}>
            <span className="yys-bottom-navigation-item">{item.icon}<span>{item.label}</span></span>
          </Button>)}
        </nav>;
}
