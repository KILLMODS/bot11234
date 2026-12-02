import { Home, Search, User } from 'lucide-react';
import { motion } from 'motion/react';
import { IOS_SPRING_PILL, IOS_SPRING_SNAPPY } from '../lib/motion';
import { triggerHaptic } from '../lib/telegram';
import type { TabId } from '../types';

interface LiquidNavBarProps {
  activeTab: TabId;
  onChange: (tab: TabId) => void;
}

const NAV_ITEMS: ReadonlyArray<{ id: TabId; label: string; Icon: typeof Home }> = [
  { id: 'home', label: 'Главная', Icon: Home },
  { id: 'search', label: 'Поиск', Icon: Search },
  { id: 'profile', label: 'Профиль', Icon: User },
];

export function LiquidNavBar({ activeTab, onChange }: LiquidNavBarProps) {
  return (
    <div
      className="fixed inset-x-0 bottom-0 z-40 flex justify-center px-4 pointer-events-none"
      style={{ paddingBottom: 'max(14px, env(safe-area-inset-bottom))' }}
    >
      <motion.nav
        initial={{ opacity: 0, y: 26, scale: 0.92 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={IOS_SPRING_PILL}
        aria-label="Основная навигация"
        className="pointer-events-auto liquid-nav-dock relative grid grid-cols-3 items-center w-full max-w-[360px] rounded-full p-1.5"
      >
        {NAV_ITEMS.map(({ id, label, Icon }) => {
          const isActive = activeTab === id;
          return (
            <motion.button
              key={id}
              type="button"
              whileTap={{ scale: 0.91 }}
              transition={IOS_SPRING_SNAPPY}
              onClick={() => {
                if (!isActive) {
                  triggerHaptic('selection');
                  onChange(id);
                }
              }}
              aria-current={isActive ? 'page' : undefined}
              className={`relative z-10 flex flex-col items-center justify-center min-h-[52px] rounded-full px-3 py-1.5 transition-colors duration-200 select-none cursor-pointer focus:outline-none ${
                isActive
                  ? 'text-[#007aff] dark:text-[#38bdf8]'
                  : 'text-[#1e293b]/80 dark:text-slate-200/80 hover:text-[#0f172a] dark:hover:text-white'
              }`}
            >
              {isActive && (
                <motion.span
                  layoutId="ios-liquid-nav-pill"
                  transition={IOS_SPRING_PILL}
                  className="liquid-nav-pill absolute inset-0 rounded-full -z-10"
                />
              )}
              <motion.span
                animate={
                  isActive
                    ? { scale: 1.08, y: -1 }
                    : { scale: 1, y: 0 }
                }
                transition={IOS_SPRING_PILL}
                className="flex items-center justify-center"
              >
                <Icon size={21} strokeWidth={isActive ? 2.25 : 1.9} />
              </motion.span>
              <span className="mt-0.5 text-[11px] font-semibold tracking-[-0.01em] leading-none">
                {label}
              </span>
            </motion.button>
          );
        })}
      </motion.nav>
    </div>
  );
}
