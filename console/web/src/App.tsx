import { useEffect, useState } from 'react';
import { InternationalizationProvider } from '@astryxdesign/core/i18n';
import { LayerProvider } from '@astryxdesign/core/Layer';
import { Theme, type ThemeMode } from '@astryxdesign/core/theme';
import { defaultThemeSlug, themes } from '../astryx-themes.js';
import { ConsoleShell } from './ConsoleShell';
import { ZH_CN_MESSAGES } from './i18n/zhCn';
import { readThemePreference, writeThemePreference } from './utils/theme';

export { ConsoleShell };

export function App() {
  const [themeMode, setThemeMode] = useState<ThemeMode>(() => readThemePreference());

  useEffect(() => {
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', themeMode === 'dark' ? '#1b1b1b' : '#f1f1f1');
  }, [themeMode]);

  const handleToggleTheme = () => {
    setThemeMode((prev) => {
      const next: ThemeMode = prev === 'dark' ? 'light' : 'dark';
      writeThemePreference(next);
      return next;
    });
  };

  return (
    <Theme theme={themes[defaultThemeSlug]} mode={themeMode}>
      <InternationalizationProvider locale="zh-CN" messages={ZH_CN_MESSAGES}>
        <LayerProvider
          toast={{ position: 'bottomEnd', maxVisible: 3 }}
          inset={{ blockEnd: 'var(--yys-toast-inset, 0px)' }}
        >
          <ConsoleShell themeMode={themeMode} onToggleTheme={handleToggleTheme} />
        </LayerProvider>
      </InternationalizationProvider>
    </Theme>
  );
}

export default App;
