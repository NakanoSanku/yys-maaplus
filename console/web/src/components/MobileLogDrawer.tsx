import { Drawer, DrawerHeader } from '@astryxdesign/core/Drawer';
import { Layout, LayoutContent } from '@astryxdesign/core/Layout';
import type { LogEntry } from '../api/types';
import type { LogHistoryState } from '../hooks/useConsoleLogs';
import { VirtualizedLogPane, type LogFocus } from './VirtualizedLogPane';

export interface MobileLogDrawerProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  deviceId: string;
  entries: LogEntry[];
  history?: LogHistoryState;
  focus?: LogFocus;
  onClear?: () => void;
}

export function MobileLogDrawer({
  isOpen,
  onOpenChange,
  deviceId,
  entries,
  history,
  focus,
  onClear,
}: MobileLogDrawerProps) {
  return (
    <Drawer
      isOpen={isOpen}
      onOpenChange={onOpenChange}
      width="100%"
      experimental={{ isFullWidthOnMobile: true }}
      label="实时日志"
      data-testid="mobile-log-drawer"
    >
      <Layout
        header={<DrawerHeader title="实时日志" onOpenChange={onOpenChange} hasDivider />}
        content={
          <LayoutContent className="mobile-log-layout" isScrollable={false}>
            <VirtualizedLogPane
              deviceId={deviceId}
              entries={entries}
              history={history}
              focus={focus}
              onClear={onClear}
              isPhone
            />
          </LayoutContent>
        }
      />
    </Drawer>
  );
}

export default MobileLogDrawer;
