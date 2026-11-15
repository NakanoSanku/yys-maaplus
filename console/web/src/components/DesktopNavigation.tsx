import { SideNav, SideNavItem, SideNavSection } from '@astryxdesign/core/SideNav';
import { CalendarClock, History, Home, Settings } from 'lucide-react';
type Page = 'home' | 'schedules' | 'history' | 'settings';
export default function DesktopNavigation({ page, setPage, sideNavCollapsed, setSideNavCollapsed }: {
 page: Page; setPage: (page: Page) => void; sideNavCollapsed: boolean; setSideNavCollapsed: (value: boolean) => void;
}) { return (
            <SideNav
              collapsible={{
                isCollapsed: sideNavCollapsed,
                onCollapsedChange: setSideNavCollapsed,
              }}
            >
              <SideNavSection title="导航" isHeaderHidden>
                <SideNavItem
                  label="首页"
                  icon={<Home size={16} />}
                  isSelected={page === 'home'}
                  onClick={() => setPage('home')}
                />
                <SideNavItem
                  label="计划"
                  icon={<CalendarClock size={16} />}
                  isSelected={page === 'schedules'}
                  onClick={() => setPage('schedules')}
                />
                <SideNavItem
                  label="记录"
                  icon={<History size={16} />}
                  isSelected={page === 'history'}
                  onClick={() => setPage('history')}
                />
                <SideNavItem
                  label="设置"
                  icon={<Settings size={16} />}
                  isSelected={page === 'settings'}
                  onClick={() => setPage('settings')}
                />
              </SideNavSection>
            </SideNav>
); }
