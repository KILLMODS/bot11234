import { Search, User } from 'lucide-react';
import { motion } from 'motion/react';
import {
  IOS_SPRING_SNAPPY,
  liquidFlowChildVariants,
  liquidFlowDownVariants,
} from '../lib/motion';
import { triggerHaptic } from '../lib/telegram';
import type { HealthStatus, TabId } from '../types';

interface HomeViewProps {
  onNavigate: (tab: TabId) => void;
  health: HealthStatus | null;
}

export function HomeView({ onNavigate, health }: HomeViewProps) {
  const stats = health?.stats;
  const dbDisconnected = Boolean(
    health && !health.firestoreConnected && stats && stats.scammers === 0 && stats.guarantors === 0,
  );

  return (
    <motion.section
      variants={liquidFlowDownVariants}
      initial="hidden"
      animate="visible"
      style={{ transformOrigin: 'top center' }}
      className="flex flex-col gap-6 pt-2"
    >
      <motion.div variants={liquidFlowChildVariants}>
        <h1 className="text-[32px] font-extrabold tracking-[-0.03em] leading-[1.1] text-[var(--ink-primary)]">
          Главная
        </h1>
        <p className="mt-1.5 text-[14px] font-medium text-[var(--ink-secondary)]">
          KrakazeSkamBase · @KrakazeBaseApp
        </p>
      </motion.div>

      <div className="flex flex-col gap-3.5 max-w-md w-full">
        <motion.button
          type="button"
          variants={liquidFlowChildVariants}
          whileHover={{ scale: 1.015, y: -1 }}
          whileTap={{ scale: 0.96 }}
          transition={IOS_SPRING_SNAPPY}
          onClick={() => {
            triggerHaptic('light');
            onNavigate('search');
          }}
          className="liquid-glass-button liquid-glass-sheen group flex items-center justify-between w-full min-h-[56px] px-5 rounded-full text-left cursor-pointer"
        >
          <span className="flex items-center gap-3">
            <span className="flex items-center justify-center w-8 h-8 rounded-full bg-[#007aff]/12 dark:bg-[#38bdf8]/15 text-[#007aff] dark:text-[#38bdf8]">
              <Search size={17} strokeWidth={2.2} />
            </span>
            <span className="text-[16px] font-semibold tracking-[-0.01em] text-[var(--ink-primary)]">
              Поиск
            </span>
          </span>
          <span className="text-[13px] font-medium text-[var(--ink-secondary)]">
            Проверить по базе
          </span>
        </motion.button>

        <motion.button
          type="button"
          variants={liquidFlowChildVariants}
          whileHover={{ scale: 1.015, y: -1 }}
          whileTap={{ scale: 0.96 }}
          transition={IOS_SPRING_SNAPPY}
          onClick={() => {
            triggerHaptic('light');
            onNavigate('profile');
          }}
          className="liquid-glass-button liquid-glass-sheen group flex items-center justify-between w-full min-h-[56px] px-5 rounded-full text-left cursor-pointer"
        >
          <span className="flex items-center gap-3">
            <span className="flex items-center justify-center w-8 h-8 rounded-full bg-slate-500/12 dark:bg-white/10 text-[var(--ink-primary)]">
              <User size={17} strokeWidth={2.1} />
            </span>
            <span className="text-[16px] font-semibold tracking-[-0.01em] text-[var(--ink-primary)]">
              Профиль
            </span>
          </span>
          <span className="text-[13px] font-medium text-[var(--ink-secondary)]">
            Ваша карточка
          </span>
        </motion.button>
      </div>

      {stats && !dbDisconnected && (
        <motion.p
          variants={liquidFlowChildVariants}
          className="text-[13px] font-medium text-[var(--ink-secondary)] font-mono-tabular"
        >
          В базе: {stats.scammers.toLocaleString('ru-RU')} записей · {stats.guarantors.toLocaleString('ru-RU')} гарантов
        </motion.p>
      )}

      {dbDisconnected && (
        <motion.p
          variants={liquidFlowChildVariants}
          className="text-[13px] font-medium text-amber-600 dark:text-amber-400"
        >
          База не подключена к Firestore: проверьте переменную FIREBASE_SERVICE_ACCOUNT_JSON на сервере
          {health?.syncError ? ` (${health.syncError})` : ''}.
        </motion.p>
      )}
    </motion.section>
  );
}
