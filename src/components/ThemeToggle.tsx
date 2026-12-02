import { Moon, Sun } from 'lucide-react';
import { AnimatePresence, motion } from 'motion/react';
import { IOS_SPRING_SNAPPY } from '../lib/motion';
import { triggerHaptic } from '../lib/telegram';
import type { ThemeMode } from '../types';

interface ThemeToggleProps {
  theme: ThemeMode;
  onToggle: () => void;
}

export function ThemeToggle({ theme, onToggle }: ThemeToggleProps) {
  const isDark = theme === 'dark';

  return (
    <motion.button
      type="button"
      whileTap={{ scale: 0.92 }}
      whileHover={{ scale: 1.02 }}
      transition={IOS_SPRING_SNAPPY}
      onClick={() => {
        triggerHaptic('light');
        onToggle();
      }}
      aria-label={isDark ? 'Переключить на светлую тему' : 'Переключить на тёмную тему'}
      className="liquid-glass-button liquid-glass-sheen inline-flex items-center gap-2 min-h-[44px] px-3.5 rounded-full text-[13px] font-semibold text-[var(--ink-primary)] cursor-pointer select-none"
    >
      <AnimatePresence mode="wait" initial={false}>
        {isDark ? (
          <motion.span
            key="sun"
            initial={{ opacity: 0, rotate: -45, scale: 0.7 }}
            animate={{ opacity: 1, rotate: 0, scale: 1 }}
            exit={{ opacity: 0, rotate: 45, scale: 0.7 }}
            transition={IOS_SPRING_SNAPPY}
            className="inline-flex items-center gap-2"
          >
            <Sun size={16} strokeWidth={2.1} className="text-amber-300" />
            <span>Светлая</span>
          </motion.span>
        ) : (
          <motion.span
            key="moon"
            initial={{ opacity: 0, rotate: 45, scale: 0.7 }}
            animate={{ opacity: 1, rotate: 0, scale: 1 }}
            exit={{ opacity: 0, rotate: -45, scale: 0.7 }}
            transition={IOS_SPRING_SNAPPY}
            className="inline-flex items-center gap-2"
          >
            <Moon size={16} strokeWidth={2.1} className="text-[#007aff]" />
            <span>Тёмная</span>
          </motion.span>
        )}
      </AnimatePresence>
    </motion.button>
  );
}
