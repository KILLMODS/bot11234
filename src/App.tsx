import { AnimatePresence, MotionConfig, motion } from 'motion/react';
import { useEffect, useState } from 'react';
import { HomeView } from './components/HomeView';
import { LiquidNavBar } from './components/LiquidNavBar';
import { ProfileView } from './components/ProfileView';
import { SearchView } from './components/SearchView';
import { ThemeToggle } from './components/ThemeToggle';
import { tabSlideVariants } from './lib/motion';
import {
  getInitialThemeMode,
  getTelegramWebApp,
  syncTelegramChromeTheme,
} from './lib/telegram';
import type { HealthStatus, TabId, ThemeMode } from './types';

const TAB_ORDER: Record<TabId, number> = {
  home: 0,
  search: 1,
  profile: 2,
};

export default function App() {
  const [{ activeTab, direction }, setNavState] = useState<{
    activeTab: TabId;
    direction: number;
  }>({ activeTab: 'home', direction: 0 });
  const [theme, setTheme] = useState<ThemeMode>(getInitialThemeMode);
  const [health, setHealth] = useState<HealthStatus | null>(null);

  const navigateTab = (nextTab: TabId) => {
    setNavState((prev) => {
      if (prev.activeTab === nextTab) return prev;
      return {
        activeTab: nextTab,
        direction: TAB_ORDER[nextTab] - TAB_ORDER[prev.activeTab],
      };
    });
  };

  useEffect(() => {
    const tg = getTelegramWebApp();
    tg?.ready?.();
    tg?.expand?.();

    const handleTgTheme = () => {
      if (window.localStorage.getItem('krakaze_theme')) return;
      const scheme = getTelegramWebApp()?.colorScheme;
      if (scheme === 'dark' || scheme === 'light') {
        setTheme(scheme);
      }
    };

    tg?.onEvent?.('themeChanged', handleTgTheme);
    return () => {
      tg?.offEvent?.('themeChanged', handleTgTheme);
    };
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    syncTelegramChromeTheme(theme);
  }, [theme]);

  useEffect(() => {
    let active = true;
    fetch('/api/health')
      .then((r) => r.json())
      .then((data: Partial<HealthStatus> & { ok?: boolean }) => {
        if (active && data.ok && data.stats) {
          setHealth({
            firestoreConfigured: Boolean(data.firestoreConfigured),
            firestoreConnected: Boolean(data.firestoreConnected),
            botTokenConfigured: Boolean(data.botTokenConfigured),
            syncError: data.syncError ?? null,
            stats: data.stats,
          });
        }
      })
      .catch(() => {
        // Ignore silent background summary fetch failure
      });
    return () => {
      active = false;
    };
  }, []);

  const toggleTheme = () => {
    setTheme((prev) => {
      const next: ThemeMode = prev === 'dark' ? 'light' : 'dark';
      window.localStorage.setItem('krakaze_theme', next);
      return next;
    });
  };

  return (
    <MotionConfig reducedMotion="user">
      <svg
        aria-hidden="true"
        width="0"
        height="0"
        style={{ position: 'absolute', width: 0, height: 0, overflow: 'hidden', pointerEvents: 'none' }}
      >
        <defs>
          <filter
            id="liquid-glass-distortion"
            x="0%"
            y="0%"
            width="100%"
            height="100%"
            filterUnits="objectBoundingBox"
          >
            <feTurbulence
              type="fractalNoise"
              baseFrequency="0.011 0.011"
              numOctaves="2"
              seed="92"
              result="noise"
            />
            <feGaussianBlur in="noise" stdDeviation="2" result="softNoise" />
            <feDisplacementMap
              in="SourceGraphic"
              in2="softNoise"
              scale="77"
              xChannelSelector="R"
              yChannelSelector="G"
            />
          </filter>
        </defs>
      </svg>

      <div className="liquid-canvas min-h-[100dvh] w-full flex flex-col overflow-x-clip">
        {/* Compact top bar with theme toggle */}
        <header className="w-full max-w-xl mx-auto px-5 pt-3.5 pb-1 flex items-center justify-between">
          <span className="text-[13px] font-bold tracking-[-0.01em] text-[var(--ink-secondary)]">
            KrakazeSkamBase
          </span>
          <ThemeToggle theme={theme} onToggle={toggleTheme} />
        </header>

        {/* Main scrollable content area with direction-aware iOS tab transitions */}
        <main className="flex-1 w-full max-w-xl mx-auto px-5 pt-2 pb-28">
          <AnimatePresence mode="wait" custom={direction} initial={false}>
            <motion.div
              key={activeTab}
              custom={direction}
              variants={tabSlideVariants}
              initial="enter"
              animate="center"
              exit="exit"
            >
              {activeTab === 'home' && <HomeView onNavigate={navigateTab} health={health} />}
              {activeTab === 'search' && <SearchView />}
              {activeTab === 'profile' && <ProfileView onNavigate={navigateTab} />}
            </motion.div>
          </AnimatePresence>
        </main>

        <LiquidNavBar activeTab={activeTab} onChange={navigateTab} />
      </div>
    </MotionConfig>
  );
}
