import {
  AlertTriangle,
  BadgeCheck,
  ExternalLink,
  Flag,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  UserCheck,
} from 'lucide-react';
import { motion } from 'motion/react';
import {
  IOS_SPRING_FLUID,
  IOS_SPRING_SNAPPY,
  liquidFlowChildVariants,
  liquidFlowDownVariants,
} from '../lib/motion';
import { triggerHaptic, tryOpenInTelegramWebApp } from '../lib/telegram';
import type { ProfileLookupResult, ProfileStatusKind } from '../types';

interface ProfileResultCardProps {
  profile: ProfileLookupResult;
  variant: 'search' | 'self';
  votingType?: 'like' | 'dislike' | null;
  voteNotice?: string | null;
  onVote?: (voteType: 'like' | 'dislike') => void;
}

const STATUS_THEMES: Record<
  ProfileStatusKind,
  {
    accentText: string;
    iconBg: string;
    barColor: string;
    Icon: typeof ShieldCheck;
  }
> = {
  scammer: {
    accentText: 'text-rose-600 dark:text-rose-400',
    iconBg: 'bg-rose-500/14 text-rose-600 dark:text-rose-400',
    barColor: 'bg-rose-500',
    Icon: ShieldAlert,
  },
  suspicious: {
    accentText: 'text-amber-600 dark:text-amber-400',
    iconBg: 'bg-amber-500/15 text-amber-600 dark:text-amber-400',
    barColor: 'bg-amber-500',
    Icon: AlertTriangle,
  },
  guarantor: {
    accentText: 'text-emerald-600 dark:text-emerald-400',
    iconBg: 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400',
    barColor: 'bg-emerald-500',
    Icon: ShieldCheck,
  },
  verified: {
    accentText: 'text-sky-600 dark:text-sky-400',
    iconBg: 'bg-sky-500/15 text-sky-600 dark:text-sky-400',
    barColor: 'bg-sky-500',
    Icon: BadgeCheck,
  },
  vouched: {
    accentText: 'text-teal-600 dark:text-teal-400',
    iconBg: 'bg-teal-500/15 text-teal-600 dark:text-teal-400',
    barColor: 'bg-teal-500',
    Icon: UserCheck,
  },
  unverified: {
    accentText: 'text-[var(--ink-secondary)]',
    iconBg: 'bg-slate-500/12 dark:bg-white/10 text-[var(--ink-secondary)]',
    barColor: 'bg-[#007aff] dark:bg-[#38bdf8]',
    Icon: UserCheck,
  },
};

function getInitials(name: string, username: string): string {
  const clean = (name || username || '?').replace(/^@/, '').trim();
  const parts = clean.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return clean.slice(0, 2).toUpperCase();
}

function resolveProGradient(bgType: string, bgValue: string): string | undefined {
  if (bgType === 'color' && /^#[0-9a-fA-F]{6}$/.test(bgValue)) {
    return `linear-gradient(135deg, ${bgValue}33 0%, transparent 70%)`;
  }
  const presets: Record<string, string> = {
    gold: 'linear-gradient(135deg, rgba(217, 160, 48, 0.24) 0%, transparent 72%)',
    violet: 'linear-gradient(135deg, rgba(147, 51, 234, 0.24) 0%, transparent 72%)',
    crimson: 'linear-gradient(135deg, rgba(225, 29, 72, 0.22) 0%, transparent 72%)',
    emerald: 'linear-gradient(135deg, rgba(16, 185, 129, 0.22) 0%, transparent 72%)',
    ocean: 'linear-gradient(135deg, rgba(14, 165, 233, 0.22) 0%, transparent 72%)',
    midnight: 'linear-gradient(135deg, rgba(71, 85, 105, 0.28) 0%, transparent 72%)',
    sunset: 'linear-gradient(135deg, rgba(249, 115, 22, 0.22) 0%, transparent 72%)',
  };
  if (bgType === 'preset' && presets[bgValue]) {
    return presets[bgValue];
  }
  return undefined;
}

export function ProfileResultCard({
  profile,
  variant,
  votingType,
  voteNotice,
  onVote,
}: ProfileResultCardProps) {
  const theme = STATUS_THEMES[profile.status] ?? STATUS_THEMES.unverified;
  const StatusIcon = theme.Icon;
  const proGradient = profile.pro.active
    ? resolveProGradient(profile.pro.bgType, profile.pro.bgValue)
    : undefined;

  const displayName = [
    profile.pro.active && profile.pro.prefix ? `[${profile.pro.prefix}]` : '',
    profile.fullName,
  ]
    .filter(Boolean)
    .join(' ');

  const proofUrl = profile.scamRecord?.proofUrl || profile.guarantorRecord?.proofUrl || '';
  const showVotes = variant === 'search' && !profile.hideVoteButtons && typeof onVote === 'function';
  const trustRatio = Math.max(0.04, Math.min(1, profile.trustScore / 100));

  return (
    <motion.div
      variants={liquidFlowDownVariants}
      initial="hidden"
      animate="visible"
      exit="exit"
      style={{
        transformOrigin: 'top center',
        ...(proGradient ? { backgroundImage: proGradient } : {}),
      }}
      className="liquid-glass rounded-[28px] p-5 sm:p-6 flex flex-col gap-5"
    >
      {/* Top Identity Block */}
      <motion.div
        variants={liquidFlowChildVariants}
        className={
          variant === 'self'
            ? 'flex flex-col items-center text-center pt-1 pb-2'
            : 'flex items-center gap-4'
        }
      >
        <motion.div
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={IOS_SPRING_FLUID}
          className={`relative shrink-0 flex items-center justify-center rounded-full overflow-hidden liquid-glass-well font-bold tracking-tight text-[var(--ink-primary)] ${
            variant === 'self' ? 'w-22 h-22 text-[24px] mb-3.5' : 'w-14 h-14 text-[18px]'
          }`}
        >
          {profile.avatarUrl ? (
            <img
              src={profile.avatarUrl}
              alt={profile.fullName}
              className="w-full h-full object-cover"
              referrerPolicy="no-referrer"
            />
          ) : (
            <span>{getInitials(profile.fullName, profile.username)}</span>
          )}
        </motion.div>

        <div className={variant === 'self' ? 'flex flex-col items-center' : 'min-w-0 flex-1'}>
          <h2 className="text-[20px] font-bold tracking-[-0.02em] leading-snug text-[var(--ink-primary)] break-words">
            {displayName}
          </h2>
          <p className="mt-0.5 text-[14px] font-medium text-[var(--ink-secondary)] truncate max-w-full">
            {profile.username ? `@${profile.username}` : 'Без @username'}
            {profile.isPremium ? ' · Premium' : ''}
            {profile.pro.active ? ' · PRO' : ''}
          </p>
        </div>
      </motion.div>

      {/* Centered Telegram ID showcase for self-profile */}
      {variant === 'self' && profile.userId && (
        <motion.div
          variants={liquidFlowChildVariants}
          className="flex flex-col items-center text-center py-1"
        >
          <span className="text-[12px] font-medium text-[var(--ink-secondary)]">
            ID пользователя
          </span>
          <span className="mt-0.5 text-[19px] font-bold tracking-[-0.01em] font-mono-tabular text-[var(--ink-primary)]">
            {profile.userId.toLocaleString('ru-RU').replace(/\u00a0/g, ' ')}
          </span>
        </motion.div>
      )}

      {/* Verdict Banner */}
      <motion.div
        variants={liquidFlowChildVariants}
        className="liquid-glass-well rounded-[20px] p-4 flex items-start gap-3.5"
      >
        <div className={`shrink-0 w-10 h-10 rounded-full flex items-center justify-center ${theme.iconBg}`}>
          <StatusIcon size={20} strokeWidth={2.2} />
        </div>
        <div className="min-w-0 flex-1">
          <div className={`text-[15px] font-bold tracking-[-0.01em] ${theme.accentText}`}>
            {profile.statusLabel}
          </div>
          <p className="mt-0.5 text-[13px] leading-relaxed text-[var(--ink-secondary)]">
            {profile.statusDescription}
          </p>
        </div>
      </motion.div>

      {/* Key Metrics */}
      <motion.div variants={liquidFlowChildVariants} className="flex flex-col gap-3">
        {!profile.hideReputation ? (
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between text-[13px]">
              <span className="font-medium text-[var(--ink-secondary)]">Доверенность</span>
              <span className="font-bold font-mono-tabular text-[var(--ink-primary)]">
                {profile.trustScore} / 100
              </span>
            </div>
            <div className="h-2 w-full rounded-full liquid-glass-well overflow-hidden">
              <motion.div
                initial={{ scaleX: 0 }}
                animate={{ scaleX: trustRatio }}
                transition={IOS_SPRING_FLUID}
                style={{ transformOrigin: 'left center' }}
                className={`h-full w-full rounded-full ${theme.barColor}`}
              />
            </div>
          </div>
        ) : (
          <div className="flex items-center justify-between text-[13px]">
            <span className="font-medium text-[var(--ink-secondary)]">Доверенность</span>
            <span className="font-semibold text-[var(--ink-secondary)]">Скрыта (PRO)</span>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] font-medium text-[var(--ink-secondary)] font-mono-tabular">
          {variant === 'search' && profile.userId && <span>ID: {profile.userId}</span>}
          {variant === 'search' && profile.userId && <span aria-hidden="true">·</span>}
          <span>Проверок профиля: {profile.checksCount}</span>
          {!profile.hideReputation && (
            <>
              <span aria-hidden="true">·</span>
              <span>
                +{profile.likes} / -{profile.dislikes}
              </span>
            </>
          )}
        </div>
      </motion.div>

      {/* Detailed Record Info */}
      {profile.scamRecord && (
        <motion.div
          variants={liquidFlowChildVariants}
          className="liquid-glass-well rounded-[20px] p-4 flex flex-col gap-2 text-[13px]"
        >
          <div className="flex justify-between gap-3">
            <span className="text-[var(--ink-secondary)] shrink-0">Причина</span>
            <span className="font-semibold text-right text-[var(--ink-primary)] break-words">
              {profile.scamRecord.reason}
            </span>
          </div>
          {profile.scamRecord.entryType === 'scammer' && (
            <div className="flex justify-between gap-3">
              <span className="text-[var(--ink-secondary)] shrink-0">Ущерб</span>
              <span className="font-semibold text-right text-[var(--ink-primary)] font-mono-tabular">
                {profile.scamRecord.damage || 'Не указан'}
              </span>
            </div>
          )}
          {profile.scamRecord.addedAt && (
            <div className="flex justify-between gap-3">
              <span className="text-[var(--ink-secondary)] shrink-0">Дата</span>
              <span className="font-medium text-right text-[var(--ink-secondary)] font-mono-tabular">
                {profile.scamRecord.addedAt}
              </span>
            </div>
          )}
        </motion.div>
      )}

      {profile.guarantorRecord && profile.guarantorRecord.note && (
        <motion.div
          variants={liquidFlowChildVariants}
          className="liquid-glass-well rounded-[20px] p-4 text-[13px]"
        >
          <div className="text-[var(--ink-secondary)] mb-1">Примечание</div>
          <p className="font-medium text-[var(--ink-primary)] leading-relaxed">
            {profile.guarantorRecord.note}
          </p>
        </motion.div>
      )}

      {profile.vouchRecord && (
        <motion.div
          variants={liquidFlowChildVariants}
          className="liquid-glass-well rounded-[20px] p-4 flex flex-col gap-2 text-[13px]"
        >
          <div className="flex justify-between gap-3">
            <span className="text-[var(--ink-secondary)] shrink-0">Поручитель</span>
            <span className="font-semibold text-right text-[var(--ink-primary)]">
              {profile.vouchRecord.guarantorName}
              {profile.vouchRecord.guarantorUsername
                ? ` (@${profile.vouchRecord.guarantorUsername})`
                : ''}
            </span>
          </div>
          <div className="flex justify-between gap-3">
            <span className="text-[var(--ink-secondary)] shrink-0">Лимит</span>
            <span className="font-semibold text-right text-[var(--ink-primary)]">
              {profile.vouchRecord.limitText}
            </span>
          </div>
        </motion.div>
      )}

      {(profile.pro.active || profile.volunteer?.active || profile.extraUsernames.length > 0) && (
        <motion.div
          variants={liquidFlowChildVariants}
          className="flex flex-col gap-1.5 text-[13px] text-[var(--ink-secondary)]"
        >
          {profile.pro.active && (
            <div className="flex items-center gap-2 font-medium text-[var(--ink-primary)]">
              <Sparkles size={14} className="text-amber-500 shrink-0" />
              <span>Активна подписка PRO</span>
            </div>
          )}
          {profile.volunteer?.active && (
            <div className="font-medium">
              Волонтёр · Одобрено заявок: {profile.volunteer.approvedCount} · Репутация: +
              {profile.volunteer.repEarned}
            </div>
          )}
          {profile.extraUsernames.length > 0 && (
            <div className="break-words">
              Другие юзернеймы: {profile.extraUsernames.map((u) => `@${u}`).join(', ')}
            </div>
          )}
        </motion.div>
      )}

      {/* Interactive Actions */}
      {variant === 'search' && (
        <motion.div variants={liquidFlowChildVariants} className="flex flex-col gap-2.5 pt-1">
          {showVotes && (
            <div className="grid grid-cols-2 gap-2.5">
              <motion.button
                type="button"
                whileHover={!votingType && !profile.viewerVote ? { scale: 1.02 } : undefined}
                whileTap={!votingType && !profile.viewerVote ? { scale: 0.94 } : undefined}
                transition={IOS_SPRING_SNAPPY}
                disabled={Boolean(votingType) || Boolean(profile.viewerVote)}
                onClick={() => {
                  triggerHaptic('light');
                  onVote?.('like');
                }}
                className={`min-h-[44px] px-4 rounded-full inline-flex items-center justify-center gap-2 text-[14px] font-semibold cursor-pointer disabled:cursor-default ${
                  profile.viewerVote === 'like'
                    ? 'bg-emerald-500/20 text-emerald-600 dark:text-emerald-300 border border-emerald-500/40'
                    : 'liquid-glass-button liquid-glass-sheen text-[var(--ink-primary)] disabled:opacity-60'
                }`}
              >
                <ThumbsUp size={16} strokeWidth={2.1} />
                <span>Лайк</span>
                <span className="font-mono-tabular text-[13px] opacity-85">({profile.likes})</span>
              </motion.button>

              <motion.button
                type="button"
                whileHover={!votingType && !profile.viewerVote ? { scale: 1.02 } : undefined}
                whileTap={!votingType && !profile.viewerVote ? { scale: 0.94 } : undefined}
                transition={IOS_SPRING_SNAPPY}
                disabled={Boolean(votingType) || Boolean(profile.viewerVote)}
                onClick={() => {
                  triggerHaptic('light');
                  onVote?.('dislike');
                }}
                className={`min-h-[44px] px-4 rounded-full inline-flex items-center justify-center gap-2 text-[14px] font-semibold cursor-pointer disabled:cursor-default ${
                  profile.viewerVote === 'dislike'
                    ? 'bg-rose-500/20 text-rose-600 dark:text-rose-300 border border-rose-500/40'
                    : 'liquid-glass-button liquid-glass-sheen text-[var(--ink-primary)] disabled:opacity-60'
                }`}
              >
                <ThumbsDown size={16} strokeWidth={2.1} />
                <span>Дизлайк</span>
                <span className="font-mono-tabular text-[13px] opacity-85">({profile.dislikes})</span>
              </motion.button>
            </div>
          )}

          {voteNotice && (
            <motion.p
              initial={{ opacity: 0, y: -4, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={IOS_SPRING_SNAPPY}
              className="text-[12px] font-medium text-center text-[var(--ink-secondary)]"
            >
              {voteNotice}
            </motion.p>
          )}

          <div className="flex flex-wrap gap-2.5">
            {proofUrl && (
              <motion.a
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.95 }}
                transition={IOS_SPRING_SNAPPY}
                href={proofUrl}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => {
                  if (tryOpenInTelegramWebApp(proofUrl)) {
                    e.preventDefault();
                  }
                }}
                className="flex-1 min-w-[140px] min-h-[44px] px-4 rounded-full liquid-glass-button liquid-glass-sheen inline-flex items-center justify-center gap-2 text-[14px] font-semibold text-[#007aff] dark:text-[#38bdf8]"
              >
                <ExternalLink size={15} strokeWidth={2.2} />
                <span>Открыть пруфы</span>
              </motion.a>
            )}

            <motion.a
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.95 }}
              transition={IOS_SPRING_SNAPPY}
              href={profile.reportDeepLink}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => {
                triggerHaptic('light');
                if (tryOpenInTelegramWebApp(profile.reportDeepLink)) {
                  e.preventDefault();
                }
              }}
              className="flex-1 min-w-[140px] min-h-[44px] px-4 rounded-full liquid-glass-button liquid-glass-sheen inline-flex items-center justify-center gap-2 text-[14px] font-semibold text-rose-600 dark:text-rose-400"
            >
              <Flag size={15} strokeWidth={2.2} />
              <span>Подать жалобу</span>
            </motion.a>
          </div>
        </motion.div>
      )}
    </motion.div>
  );
}
