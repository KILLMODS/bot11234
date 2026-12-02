import { ExternalLink, Loader2, RefreshCw, Search, Shield } from 'lucide-react';
import { AnimatePresence, motion } from 'motion/react';
import { useCallback, useEffect, useState } from 'react';
import { IOS_SPRING_FLUID, IOS_SPRING_SNAPPY } from '../lib/motion';
import { getTelegramInitData, triggerHaptic, tryOpenInTelegramWebApp } from '../lib/telegram';
import type { ProfileLookupResult, TabId } from '../types';
import { ProfileResultCard } from './ProfileResultCard';

interface ProfileViewProps {
  onNavigate: (tab: TabId) => void;
}

const BOT_START_URL = 'https://t.me/KrakazeBaseApp';

export function ProfileView({ onNavigate }: ProfileViewProps) {
  const [profile, setProfile] = useState<ProfileLookupResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const fetchProfile = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const initData = getTelegramInitData();
      const resp = await fetch('/api/profile', {
        headers: initData ? { 'X-Telegram-Init-Data': initData } : {},
      });
      const data = (await resp.json()) as {
        ok: boolean;
        profile?: ProfileLookupResult;
        error?: string;
      };
      if (!resp.ok || !data.ok || !data.profile) {
        setProfile(null);
        setErrorMsg(data.error || 'Откройте мини-приложение внутри Telegram.');
        return;
      }
      setProfile(data.profile);
    } catch {
      setErrorMsg('Не удалось загрузить профиль с сервера.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchProfile();
  }, [fetchProfile]);

  return (
    <section className="flex flex-col gap-5 pt-2">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-[32px] font-extrabold tracking-[-0.03em] leading-[1.1] text-[var(--ink-primary)]">
          Профиль
        </h1>

        <motion.button
          type="button"
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.9 }}
          transition={IOS_SPRING_SNAPPY}
          onClick={() => {
            triggerHaptic('light');
            void fetchProfile();
          }}
          disabled={loading}
          aria-label="Обновить профиль"
          className="liquid-glass-button inline-flex items-center justify-center w-11 h-11 rounded-full text-[var(--ink-primary)] disabled:opacity-50 cursor-pointer"
        >
          <RefreshCw size={17} strokeWidth={2.1} className={loading ? 'animate-spin' : ''} />
        </motion.button>
      </div>

      <AnimatePresence mode="wait">
        {loading && !profile && (
          <motion.div
            key="profile-loading"
            initial={{ opacity: 0, scale: 0.94, filter: 'blur(6px)' }}
            animate={{ opacity: 1, scale: 1, filter: 'blur(0px)' }}
            exit={{ opacity: 0, scale: 0.95, filter: 'blur(5px)' }}
            transition={IOS_SPRING_FLUID}
            className="liquid-glass rounded-[28px] p-10 flex flex-col items-center justify-center gap-3 text-center"
          >
            <Loader2 size={24} className="animate-spin text-[#007aff] dark:text-[#38bdf8]" />
            <p className="text-[14px] font-medium text-[var(--ink-secondary)]">
              Загружаю ваш профиль из базы...
            </p>
          </motion.div>
        )}

        {!loading && profile && <ProfileResultCard key="profile-card" profile={profile} variant="self" />}

        {!loading && !profile && errorMsg && (
          <motion.div
            key="profile-guest"
            initial={{ opacity: 0, y: -14, scale: 0.93, filter: 'blur(8px)' }}
            animate={{ opacity: 1, y: 0, scale: 1, filter: 'blur(0px)' }}
            exit={{ opacity: 0, scale: 0.95, filter: 'blur(5px)' }}
            transition={IOS_SPRING_FLUID}
            style={{ transformOrigin: 'top center' }}
            className="liquid-glass rounded-[28px] p-6 flex flex-col items-center text-center gap-4"
          >
            <div className="w-16 h-16 rounded-full liquid-glass-well flex items-center justify-center text-[#007aff] dark:text-[#38bdf8]">
              <Shield size={28} strokeWidth={2} />
            </div>
            <div className="flex flex-col gap-1.5 max-w-xs">
              <h2 className="text-[18px] font-bold tracking-[-0.02em] text-[var(--ink-primary)]">
                Профиль Telegram
              </h2>
              <p className="text-[13.5px] leading-relaxed text-[var(--ink-secondary)]">
                {errorMsg}
              </p>
            </div>
            <div className="flex flex-col sm:flex-row gap-2.5 w-full max-w-xs pt-1">
              <motion.a
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.95 }}
                transition={IOS_SPRING_SNAPPY}
                href={BOT_START_URL}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => {
                  if (tryOpenInTelegramWebApp(BOT_START_URL)) {
                    e.preventDefault();
                  }
                }}
                className="flex-1 min-h-[44px] px-4 rounded-full liquid-glass-button liquid-glass-sheen inline-flex items-center justify-center gap-2 text-[14px] font-semibold text-[#007aff] dark:text-[#38bdf8]"
              >
                <ExternalLink size={15} />
                <span>Открыть в боте</span>
              </motion.a>
              <motion.button
                type="button"
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.95 }}
                transition={IOS_SPRING_SNAPPY}
                onClick={() => onNavigate('search')}
                className="flex-1 min-h-[44px] px-4 rounded-full liquid-glass-button liquid-glass-sheen inline-flex items-center justify-center gap-2 text-[14px] font-semibold text-[var(--ink-primary)] cursor-pointer"
              >
                <Search size={15} />
                <span>К поиску</span>
              </motion.button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
