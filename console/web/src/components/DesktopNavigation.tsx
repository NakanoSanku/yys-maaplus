import { SideNav, SideNavItem, SideNavSection } from '@astryxdesign/core/SideNav';
import { Code2, Home, Settings } from 'lucide-react';
type Page = 'home' | 'settings' | 'developer';
export default function DesktopNavigation({ page, setPage, sideNavCollapsed, setSideNavCollapsed, canAdmin = true }: {
 page: Page; setPage: (page: Page) => void; sideNavCollapsed: boolean; setSideNavCollapsed: (value: boolean) => void; canAdmin?: boolean;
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
              {canAdmin && <SideNavSection title="开发工具">
                <SideNavItem label="开发者工作台" icon={<Code2 size={16} />} isSelected={page === 'developer'} onClick={() => setPage('developer')} />
              </SideNavSection>}
            </SideNav>
); }
