import { Loader2, Search, X } from 'lucide-react';
import { AnimatePresence, motion } from 'motion/react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { IOS_SPRING_FLUID, IOS_SPRING_SNAPPY } from '../lib/motion';
import { getTelegramInitData, triggerHaptic } from '../lib/telegram';
import type { ProfileLookupResult } from '../types';
import { ProfileResultCard } from './ProfileResultCard';

export function SearchView() {
  const [query, setQuery] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [isFetching, setIsFetching] = useState(false);
  const [result, setResult] = useState<ProfileLookupResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [votingType, setVotingType] = useState<'like' | 'dislike' | null>(null);
  const [voteNotice, setVoteNotice] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const lastSearchedRef = useRef<string>('');

  const runSearch = useCallback(async (rawQuery: string) => {
    const trimmed = rawQuery.trim();
    if (!trimmed) {
      setResult(null);
      setErrorMsg(null);
      setIsFetching(false);
      return;
    }
    if (trimmed === lastSearchedRef.current && result) {
      setIsTyping(false);
      setIsFetching(false);
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setIsFetching(true);
    setErrorMsg(null);
    setVoteNotice(null);

    try {
      const initData = getTelegramInitData();
      const resp = await fetch(`/api/search?q=${encodeURIComponent(trimmed)}`, {
        headers: initData ? { 'X-Telegram-Init-Data': initData } : {},
        signal: controller.signal,
      });
      const data = (await resp.json()) as {
        ok: boolean;
        result?: ProfileLookupResult;
        error?: string;
      };

      if (!resp.ok || !data.ok || !data.result) {
        setResult(null);
        setErrorMsg(data.error || 'Не удалось выполнить проверку по базе.');
        triggerHaptic('error');
        return;
      }

      lastSearchedRef.current = trimmed;
      setResult(data.result);
      triggerHaptic(data.result.status === 'scammer' ? 'error' : 'success');
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        setErrorMsg('Ошибка соединения с сервером базы.');
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsFetching(false);
        setIsTyping(false);
      }
    }
  }, [result]);

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      abortRef.current?.abort();
      lastSearchedRef.current = '';
      setIsTyping(false);
      setIsFetching(false);
      setResult(null);
      setErrorMsg(null);
      setVoteNotice(null);
      return;
    }

    setIsTyping(true);
    setErrorMsg(null);
    const timer = window.setTimeout(() => {
      setIsTyping(false);
      void runSearch(trimmed);
    }, 480);

    return () => {
      window.clearTimeout(timer);
    };
  }, [query, runSearch]);

  const handleVote = async (voteType: 'like' | 'dislike') => {
    if (!result) return;
    setVotingType(voteType);
    setVoteNotice(null);

    try {
      const initData = getTelegramInitData();
      const resp = await fetch('/api/vote', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(initData ? { 'X-Telegram-Init-Data': initData } : {}),
        },
        body: JSON.stringify({
          targetKey: result.targetKey,
          voteType,
          userId: result.userId,
          username: result.username,
          fullName: result.fullName,
        }),
      });
      const data = (await resp.json()) as {
        ok: boolean;
        recorded?: boolean;
        likes?: number;
        dislikes?: number;
        trustScore?: number;
        viewerVote?: 'like' | 'dislike' | null;
        error?: string;
      };

      if (!resp.ok || !data.ok) {
        setVoteNotice(data.error || 'Оценка доступна при запуске внутри Telegram.');
        triggerHaptic('error');
        return;
      }

      setResult((prev) =>
        prev
          ? {
              ...prev,
              likes: typeof data.likes === 'number' ? data.likes : prev.likes,
              dislikes: typeof data.dislikes === 'number' ? data.dislikes : prev.dislikes,
              trustScore: typeof data.trustScore === 'number' ? data.trustScore : prev.trustScore,
              viewerVote: data.viewerVote ?? voteType,
            }
          : prev,
      );
      setVoteNotice(data.recorded ? 'Ваш голос учтён в рейтинге.' : 'Вы уже оценивали этот профиль.');
      triggerHaptic('success');
    } catch {
      setVoteNotice('Не удалось сохранить голос. Повторите попытку.');
    } finally {
      setVotingType(null);
    }
  };

  const showLoadingAbove = isTyping || isFetching;

  return (
    <section className="flex flex-col gap-4 pt-2">
      <h1 className="text-[32px] font-extrabold tracking-[-0.03em] leading-[1.1] text-[var(--ink-primary)]">
        Поиск
      </h1>

      <div className="flex flex-col">
        {/* Loading status flowing smoothly upward out of the search panel */}
        <div className="min-h-[28px] flex items-end pb-1.5 px-2">
          <AnimatePresence mode="wait">
            {showLoadingAbove && (
              <motion.div
                key="checking-indicator"
                initial={{ opacity: 0, y: 12, scale: 0.88, filter: 'blur(6px)' }}
                animate={{ opacity: 1, y: 0, scale: 1, filter: 'blur(0px)' }}
                exit={{ opacity: 0, y: 8, scale: 0.9, filter: 'blur(5px)' }}
                transition={IOS_SPRING_FLUID}
                style={{ transformOrigin: 'bottom left' }}
                className="inline-flex items-center gap-2 text-[13px] font-medium text-[#007aff] dark:text-[#38bdf8]"
              >
                <Loader2 size={14} className="animate-spin shrink-0" />
                <span>Проверяю пользователя по базе...</span>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Liquid Glass outer panel with gentle spring scale feedback */}
        <motion.form
          animate={{ scale: showLoadingAbove ? 1.01 : 1 }}
          transition={IOS_SPRING_SNAPPY}
          onSubmit={(e) => {
            e.preventDefault();
            if (query.trim()) {
              setIsTyping(false);
              void runSearch(query);
            }
          }}
          className="liquid-glass rounded-[26px] p-2.5 relative z-10"
        >
          <div className="liquid-glass-well flex items-center gap-2.5 h-[40px] px-3.5 rounded-full focus-within:ring-2 focus-within:ring-[#007aff]/35 dark:focus-within:ring-[#38bdf8]/35 transition-shadow">
            <Search size={16} strokeWidth={2.1} className="shrink-0 text-[var(--ink-secondary)]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="@username, ID или t.me/..."
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck={false}
              enterKeyHint="search"
              aria-label="Поиск пользователя по базе"
              className="w-full bg-transparent text-[14.5px] font-medium text-[var(--ink-primary)] placeholder:text-[var(--ink-secondary)]/80 focus:outline-none"
            />
            <AnimatePresence>
              {query.length > 0 && (
                <motion.button
                  type="button"
                  initial={{ opacity: 0, scale: 0.6 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.6 }}
                  whileTap={{ scale: 0.84 }}
                  transition={IOS_SPRING_SNAPPY}
                  onClick={() => setQuery('')}
                  aria-label="Очистить поиск"
                  className="shrink-0 flex items-center justify-center w-7 h-7 rounded-full text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] hover:bg-black/5 dark:hover:bg-white/10 transition-colors cursor-pointer"
                >
                  <X size={15} strokeWidth={2.2} />
                </motion.button>
              )}
            </AnimatePresence>
          </div>
        </motion.form>
      </div>

      {/* Validation / Fetch Error flowing smoothly down from the search bar */}
      <AnimatePresence mode="popLayout">
        {errorMsg && !showLoadingAbove && (
          <motion.div
            key="search-error"
            initial={{ opacity: 0, y: -14, scale: 0.93, filter: 'blur(6px)' }}
            animate={{ opacity: 1, y: 0, scale: 1, filter: 'blur(0px)' }}
            exit={{ opacity: 0, y: -10, scale: 0.95, filter: 'blur(4px)' }}
            transition={IOS_SPRING_FLUID}
            style={{ transformOrigin: 'top center' }}
            className="liquid-glass rounded-[22px] px-4 py-3.5 text-[13.5px] font-medium text-rose-600 dark:text-rose-400"
          >
            {errorMsg}
          </motion.div>
        )}

        {/* Live Database Result Card flowing smoothly downward out of the search bar */}
        {result && !isTyping && (
          <ProfileResultCard
            key={result.targetKey}
            profile={result}
            variant="search"
            votingType={votingType}
            voteNotice={voteNotice}
            onVote={handleVote}
          />
        )}
      </AnimatePresence>
    </section>
  );
}
