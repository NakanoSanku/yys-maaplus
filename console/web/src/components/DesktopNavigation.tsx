import { SideNav, SideNavItem, SideNavSection } from '@astryxdesign/core/SideNav';
import { Home, Settings } from 'lucide-react';
type Page = 'home' | 'settings';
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
                  label="设置"
                  icon={<Settings size={16} />}
                  isSelected={page === 'settings'}
                  onClick={() => setPage('settings')}
                />
              </SideNavSection>
            </SideNav>
); }
