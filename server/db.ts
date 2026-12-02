import fs from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import type { TelegramWebAppUser } from './telegramAuth.ts';

export type ProfileStatusKind =
  | 'scammer'
  | 'suspicious'
  | 'guarantor'
  | 'verified'
  | 'vouched'
  | 'unverified';

export interface ProfileLookupResult {
  found: boolean;
  query: string;
  targetKey: string;
  userId: number | null;
  username: string;
  extraUsernames: string[];
  fullName: string;
  avatarUrl?: string;
  isPremium: boolean;
  status: ProfileStatusKind;
  statusLabel: string;
  statusDescription: string;
  trustScore: number;
  likes: number;
  dislikes: number;
  viewerVote: 'like' | 'dislike' | null;
  hideReputation: boolean;
  hideVoteButtons: boolean;
  checksCount: number;
  reportDeepLink: string;
  scamRecord: {
    id: number;
    reason: string;
    damage: string;
    proof: string;
    proofUrl: string;
    addedAt: string;
    entryType: 'scammer' | 'suspicious';
  } | null;
  guarantorRecord: {
    id: number;
    note: string;
    proofUrl: string;
    addedAt: string;
    roleType: 'guarantor' | 'verified';
  } | null;
  vouchRecord: {
    guarantorName: string;
    guarantorUsername: string;
    catalogTitle: string;
    limitText: string;
  } | null;
  pro: {
    active: boolean;
    expiresAt: number;
    prefix: string;
    emojiChar: string;
    bgType: string;
    bgValue: string;
  };
  volunteer: {
    active: boolean;
    approvedCount: number;
    repEarned: number;
  } | null;
}

export interface ParsedTargetQuery {
  ok: boolean;
  userId: number | null;
  username: string;
  error?: string;
}

const BOT_SLUG = 'KrakazeBaseApp';

function openDb(dbPath: string): DatabaseSync {
  const db = new DatabaseSync(dbPath);
  db.exec('PRAGMA busy_timeout = 5000;');
  return db;
}

export function initDbSchema(dbPath: string): void {
  const db = openDb(dbPath);
  try {
    db.exec(`
      CREATE TABLE IF NOT EXISTS scammers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE,
        username TEXT DEFAULT '',
        extra_usernames TEXT DEFAULT '',
        full_name TEXT DEFAULT '',
        reason TEXT NOT NULL,
        proof TEXT DEFAULT '',
        proof_url TEXT DEFAULT '',
        proof_media_json TEXT DEFAULT '[]',
        damage TEXT DEFAULT '',
        added_by INTEGER NOT NULL,
        added_at TEXT NOT NULL,
        entry_type TEXT DEFAULT 'scammer'
      );
      CREATE INDEX IF NOT EXISTS idx_scammers_username ON scammers(username);
      CREATE INDEX IF NOT EXISTS idx_scammers_user_id ON scammers(user_id);

      CREATE TABLE IF NOT EXISTS guarantors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE,
        username TEXT DEFAULT '',
        extra_usernames TEXT DEFAULT '',
        full_name TEXT DEFAULT '',
        note TEXT DEFAULT '',
        proof_url TEXT DEFAULT '',
        added_by INTEGER NOT NULL,
        added_at TEXT NOT NULL,
        role_type TEXT DEFAULT 'guarantor'
      );
      CREATE INDEX IF NOT EXISTS idx_guarantors_username ON guarantors(username);
      CREATE INDEX IF NOT EXISTS idx_guarantors_user_id ON guarantors(user_id);

      CREATE TABLE IF NOT EXISTS users_cache (
        user_id INTEGER PRIMARY KEY,
        username TEXT DEFAULT '',
        extra_usernames TEXT DEFAULT '',
        full_name TEXT DEFAULT '',
        updated_at TEXT NOT NULL,
        is_premium INTEGER
      );
      CREATE INDEX IF NOT EXISTS idx_ucache_username ON users_cache(username);

      CREATE TABLE IF NOT EXISTS trust_profiles (
        target_key TEXT PRIMARY KEY,
        trust_offset INTEGER NOT NULL DEFAULT 0,
        suspicious_exempt INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL
      );

      CREATE TABLE IF NOT EXISTS guarantor_catalogs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_user_id INTEGER NOT NULL,
        owner_username TEXT DEFAULT '',
        owner_name TEXT DEFAULT '',
        title TEXT NOT NULL,
        created_at TEXT NOT NULL
      );

      CREATE TABLE IF NOT EXISTS guarantor_vouches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        catalog_id INTEGER NOT NULL,
        owner_user_id INTEGER NOT NULL,
        target_user_id INTEGER,
        target_username TEXT DEFAULT '',
        target_name TEXT DEFAULT '',
        limit_text TEXT NOT NULL,
        created_at TEXT NOT NULL
      );

      CREATE TABLE IF NOT EXISTS user_votes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        target_key TEXT NOT NULL,
        voter_id INTEGER NOT NULL,
        vote_type TEXT NOT NULL CHECK(vote_type IN ('like', 'dislike')),
        voted_at TEXT NOT NULL,
        UNIQUE(target_key, voter_id)
      );
      CREATE INDEX IF NOT EXISTS idx_votes_target ON user_votes(target_key);

      CREATE TABLE IF NOT EXISTS check_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        checker_id INTEGER NOT NULL,
        query_text TEXT NOT NULL,
        is_scammer INTEGER NOT NULL DEFAULT 0,
        result_type TEXT DEFAULT 'unverified',
        checked_at TEXT NOT NULL
      );

      CREATE TABLE IF NOT EXISTS pro_profiles (
        user_id INTEGER PRIMARY KEY,
        expires_at REAL NOT NULL DEFAULT 0,
        pro_banned INTEGER NOT NULL DEFAULT 0,
        bg_type TEXT NOT NULL DEFAULT 'none',
        bg_value TEXT NOT NULL DEFAULT '',
        emoji_char TEXT NOT NULL DEFAULT '',
        emoji_custom_id TEXT NOT NULL DEFAULT '',
        prefix TEXT NOT NULL DEFAULT '',
        hide_username INTEGER NOT NULL DEFAULT 0,
        hide_reputation INTEGER NOT NULL DEFAULT 0,
        hide_vote_buttons INTEGER NOT NULL DEFAULT 0,
        notify_checks INTEGER NOT NULL DEFAULT 1,
        notify_reports INTEGER NOT NULL DEFAULT 1,
        disable_ads INTEGER NOT NULL DEFAULT 1,
        updated_at TEXT NOT NULL
      );

      CREATE TABLE IF NOT EXISTS profile_search_counts (
        target_key TEXT PRIMARY KEY,
        checks_count INTEGER NOT NULL DEFAULT 0,
        last_checked_at TEXT DEFAULT ''
      );

      CREATE TABLE IF NOT EXISTS volunteers (
        user_id INTEGER PRIMARY KEY,
        joined_at TEXT NOT NULL,
        submitted_count INTEGER NOT NULL DEFAULT 0,
        approved_count INTEGER NOT NULL DEFAULT 0,
        rejected_count INTEGER NOT NULL DEFAULT 0,
        rep_earned INTEGER NOT NULL DEFAULT 0,
        warnings_count INTEGER NOT NULL DEFAULT 0,
        is_banned INTEGER NOT NULL DEFAULT 0,
        ban_reason TEXT DEFAULT '',
        updated_at TEXT NOT NULL
      );
    `);
  } finally {
    db.close();
  }
}

export function exportCleanSnapshotBuffer(dbPath: string): Buffer | null {
  if (!fs.existsSync(dbPath)) return null;
  const db = openDb(dbPath);
  try {
    db.exec('PRAGMA wal_checkpoint(TRUNCATE);');
  } catch {
    // ignore if non-WAL
  } finally {
    db.close();
  }
  return fs.readFileSync(dbPath);
}

export function parseTargetQuery(rawInput: string): ParsedTargetQuery {
  const raw = (rawInput || '').trim();
  if (!raw) {
    return { ok: false, userId: null, username: '', error: 'Введите @username, Telegram ID или ссылку t.me/...' };
  }

  // Numeric Telegram ID
  if (/^\d{4,15}$/.test(raw)) {
    const uid = Number(raw);
    if (Number.isSafeInteger(uid) && uid > 0) {
      return { ok: true, userId: uid, username: '' };
    }
  }

  // id:12345 or ID 12345
  const idPrefix = raw.match(/^(?:id[:\s]+)(\d{4,15})$/i);
  if (idPrefix) {
    const uid = Number(idPrefix[1]);
    if (Number.isSafeInteger(uid) && uid > 0) {
      return { ok: true, userId: uid, username: '' };
    }
  }

  // Telegram link https://t.me/username or t.me/username
  const tgLink = raw.match(/^(?:https?:\/\/)?(?:t\.me|telegram\.me)\/([A-Za-z0-9_]{3,64})(?:[/?#].*)?$/i);
  if (tgLink) {
    const uname = tgLink[1].toLowerCase();
    if (!['joinchat', 'addstickers', 'c', 's', 'share', 'iv'].includes(uname)) {
      return { ok: true, userId: null, username: uname };
    }
  }

  // @username or plain username
  const cleaned = raw.replace(/^@+/, '').trim();
  if (/^[A-Za-z][A-Za-z0-9_]{3,63}$/.test(cleaned)) {
    return { ok: true, userId: null, username: cleaned.toLowerCase() };
  }

  return {
    ok: false,
    userId: null,
    username: '',
    error: 'Укажите корректный @username, числовой ID или ссылку t.me/username',
  };
}

function buildTargetKey(userId: number | null, username: string): string {
  if (userId && userId > 0) return `id:${userId}`;
  const uname = (username || '').trim().replace(/^@+/, '').toLowerCase();
  return `un:${uname.slice(0, 32)}`;
}

function buildReportDeepLink(userId: number | null, username: string): string {
  if (userId && userId > 0) {
    return `https://t.me/${BOT_SLUG}?start=rep_id_${userId}`;
  }
  const unameClean = (username || '').trim().replace(/^@+/, '').replace(/[^A-Za-z0-9_]/g, '').slice(0, 50);
  if (unameClean) {
    return `https://t.me/${BOT_SLUG}?start=rep_un_${unameClean}`;
  }
  return `https://t.me/${BOT_SLUG}`;
}

function sanitizeSafeUrl(rawUrl: unknown): string {
  const s = typeof rawUrl === 'string' ? rawUrl.trim() : '';
  if (!s) return '';
  if (/^t\.me\/[A-Za-z0-9_./?=&-]+$/i.test(s)) {
    return `https://${s}`;
  }
  try {
    const u = new URL(s);
    if (u.protocol === 'https:' || u.protocol === 'http:') {
      return u.toString();
    }
  } catch {
    return '';
  }
  return '';
}

function parseExtraUsernames(raw: unknown): string[] {
  if (typeof raw !== 'string' || !raw.trim()) return [];
  return raw
    .split(',')
    .map((u) => u.trim().replace(/^@+/, '').toLowerCase())
    .filter(Boolean);
}

function mergeAliases(primary: string, ...sources: Array<string | string[]>): string[] {
  const p = (primary || '').trim().replace(/^@+/, '').toLowerCase();
  const seen = new Set<string>(p ? [p] : []);
  const result: string[] = [];

  for (const src of sources) {
    const parts = Array.isArray(src) ? src : String(src || '').split(',');
    for (const part of parts) {
      const clean = part.trim().replace(/^@+/, '').toLowerCase();
      if (clean && !seen.has(clean)) {
        seen.add(clean);
        result.push(clean);
      }
    }
  }
  return result;
}

function isPlaceholderName(name: string, username: string, userId: number | null): boolean {
  const n = (name || '').trim();
  if (!n) return true;
  const low = n.toLowerCase();
  if (username && low === `@${username.replace(/^@+/, '').toLowerCase()}`) return true;
  if (userId && low === `id ${userId}`) return true;
  if (low.startsWith('id ') && /^\d+$/.test(low.slice(3).trim())) return true;
  return false;
}

function formatRuNow(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function findRowByIdentity(
  db: DatabaseSync,
  table: 'scammers' | 'guarantors',
  userId: number | null,
  username: string,
  extraUsernames: string[] = [],
): Record<string, unknown> | undefined {
  if (userId && userId > 0) {
    const byId = db.prepare(`SELECT * FROM ${table} WHERE user_id = ? LIMIT 1`).get(userId) as
      | Record<string, unknown>
      | undefined;
    if (byId) return byId;
  }

  const candidates = [username, ...extraUsernames]
    .map((u) => u.trim().replace(/^@+/, '').toLowerCase())
    .filter(Boolean);

  for (const un of candidates) {
    const exact = db.prepare(`SELECT * FROM ${table} WHERE LOWER(username) = ? LIMIT 1`).get(un) as
      | Record<string, unknown>
      | undefined;
    if (exact) return exact;

    const allExtras = db
      .prepare(`SELECT * FROM ${table} WHERE extra_usernames IS NOT NULL AND extra_usernames != ''`)
      .all() as Record<string, unknown>[];
    for (const row of allExtras) {
      const list = parseExtraUsernames(row.extra_usernames);
      if (list.includes(un)) return row;
    }
  }

  return undefined;
}

function lookupUserCache(
  db: DatabaseSync,
  userId: number | null,
  username: string,
): Record<string, unknown> | undefined {
  if (userId && userId > 0) {
    const byId = db.prepare('SELECT * FROM users_cache WHERE user_id = ? LIMIT 1').get(userId) as
      | Record<string, unknown>
      | undefined;
    if (byId) return byId;
  }
  const cleanUn = (username || '').trim().replace(/^@+/, '').toLowerCase();
  if (cleanUn) {
    const byUn = db.prepare('SELECT * FROM users_cache WHERE LOWER(username) = ? LIMIT 1').get(cleanUn) as
      | Record<string, unknown>
      | undefined;
    if (byUn) return byUn;

    const rows = db
      .prepare("SELECT * FROM users_cache WHERE extra_usernames IS NOT NULL AND extra_usernames != ''")
      .all() as Record<string, unknown>[];
    for (const row of rows) {
      if (parseExtraUsernames(row.extra_usernames).includes(cleanUn)) return row;
    }
  }
  return undefined;
}

function getVotesAndTrust(
  db: DatabaseSync,
  targetKey: string,
  userId: number | null,
  username: string,
  viewerId: number | null,
): {
  likes: number;
  dislikes: number;
  trustScore: number;
  suspiciousExempt: boolean;
  volunteerRep: number;
  viewerVote: 'like' | 'dislike' | null;
} {
  const keys = Array.from(
    new Set(
      [
        targetKey,
        userId && userId > 0 ? buildTargetKey(userId, '') : '',
        username ? buildTargetKey(null, username) : '',
      ].filter((k) => k && !k.endsWith(':')),
    ),
  );

  let rawLikes = 0;
  let dislikes = 0;
  let viewerVote: 'like' | 'dislike' | null = null;

  for (const k of keys) {
    const lRow = db
      .prepare("SELECT COUNT(*) AS cnt FROM user_votes WHERE target_key = ? AND vote_type = 'like'")
      .get(k) as { cnt: number };
    const dRow = db
      .prepare("SELECT COUNT(*) AS cnt FROM user_votes WHERE target_key = ? AND vote_type = 'dislike'")
      .get(k) as { cnt: number };
    rawLikes += Number(lRow?.cnt || 0);
    dislikes += Number(dRow?.cnt || 0);

    if (viewerId && !viewerVote) {
      const v = db
        .prepare('SELECT vote_type FROM user_votes WHERE target_key = ? AND voter_id = ? LIMIT 1')
        .get(k, viewerId) as { vote_type?: string } | undefined;
      if (v?.vote_type === 'like' || v?.vote_type === 'dislike') {
        viewerVote = v.vote_type;
      }
    }
  }

  let offset = 0;
  let suspiciousExempt = false;
  for (const k of keys) {
    const tp = db
      .prepare('SELECT trust_offset, suspicious_exempt FROM trust_profiles WHERE target_key = ? LIMIT 1')
      .get(k) as { trust_offset?: number; suspicious_exempt?: number } | undefined;
    if (tp) {
      offset = Number(tp.trust_offset || 0);
      suspiciousExempt = Number(tp.suspicious_exempt || 0) === 1;
      break;
    }
  }

  let volunteerRep = 0;
  if (userId && userId > 0) {
    const vRow = db
      .prepare('SELECT rep_earned, is_banned FROM volunteers WHERE user_id = ? LIMIT 1')
      .get(userId) as { rep_earned?: number; is_banned?: number } | undefined;
    if (vRow && Number(vRow.is_banned || 0) === 0) {
      volunteerRep = Math.max(0, Number(vRow.rep_earned || 0));
    }
  }

  const totalLikes = rawLikes + volunteerRep;
  const trustScore = Math.max(0, Math.min(100, 50 + totalLikes * 10 - dislikes * 10 + offset));
  return {
    likes: totalLikes,
    dislikes,
    trustScore,
    suspiciousExempt,
    volunteerRep,
    viewerVote,
  };
}

function getChecksCount(
  db: DatabaseSync,
  targetKey: string,
  userId: number | null,
  username: string,
  increment: boolean,
): number {
  const canonKey = userId || username ? buildTargetKey(userId, username) : targetKey;
  if (!canonKey || canonKey.endsWith(':')) return 0;

  if (increment) {
    const nowStr = new Date().toISOString().slice(0, 16).replace('T', ' ');
    db.prepare(`
      INSERT INTO profile_search_counts (target_key, checks_count, last_checked_at)
      VALUES (?, 1, ?)
      ON CONFLICT(target_key) DO UPDATE SET
        checks_count = profile_search_counts.checks_count + 1,
        last_checked_at = excluded.last_checked_at
    `).run(canonKey, nowStr);
  }

  const keys = Array.from(
    new Set(
      [
        canonKey,
        userId && userId > 0 ? buildTargetKey(userId, '') : '',
        username ? buildTargetKey(null, username) : '',
      ].filter((k) => k && !k.endsWith(':')),
    ),
  );
  let total = 0;
  for (const k of keys) {
    const row = db
      .prepare('SELECT checks_count FROM profile_search_counts WHERE target_key = ? LIMIT 1')
      .get(k) as { checks_count?: number } | undefined;
    total += Number(row?.checks_count || 0);
  }
  return total;
}

export function upsertUserCache(dbPath: string, user: TelegramWebAppUser): void {
  const db = openDb(dbPath);
  try {
    const fullName = [user.first_name, user.last_name].filter(Boolean).join(' ').trim();
    const uname = (user.username || '').trim().replace(/^@+/, '').toLowerCase();
    const prem = user.is_premium ? 1 : 0;
    const nowStr = formatRuNow();

    const existing = db
      .prepare('SELECT username, extra_usernames, full_name FROM users_cache WHERE user_id = ? LIMIT 1')
      .get(user.id) as { username?: string; extra_usernames?: string; full_name?: string } | undefined;

    if (existing) {
      const oldUn = (existing.username || '').trim().replace(/^@+/, '').toLowerCase();
      const finalUn = uname || oldUn;
      const aliases = mergeAliases(
        finalUn,
        existing.extra_usernames || '',
        oldUn && finalUn && oldUn !== finalUn ? oldUn : '',
      );
      const finalName = !isPlaceholderName(fullName, finalUn, user.id)
        ? fullName
        : existing.full_name || fullName;

      db.prepare(`
        UPDATE users_cache
        SET username = ?, extra_usernames = ?, full_name = ?, is_premium = ?, updated_at = ?
        WHERE user_id = ?
      `).run(finalUn, aliases.join(','), finalName, prem, nowStr, user.id);
    } else {
      db.prepare(`
        INSERT INTO users_cache (user_id, username, extra_usernames, full_name, updated_at, is_premium)
        VALUES (?, ?, '', ?, ?, ?)
      `).run(user.id, uname, fullName, nowStr, prem);
    }
  } finally {
    db.close();
  }
}

export function resolveTargetProfile(
  dbPath: string,
  opts: {
    userId: number | null;
    username: string;
    fullName?: string;
    avatarUrl?: string;
    isPremiumHint?: boolean;
    rawQuery: string;
    incrementCheck: boolean;
    checkerId?: number | null;
    viewerId?: number | null;
  },
): ProfileLookupResult {
  const db = openDb(dbPath);
  try {
    const cleanUn = (opts.username || '').trim().replace(/^@+/, '').toLowerCase();
    const cached = lookupUserCache(db, opts.userId, cleanUn);

    const effUidHint =
      opts.userId || (cached?.user_id ? Number(cached.user_id) : null);
    const effUnHint =
      cleanUn || (typeof cached?.username === 'string' ? cached.username.trim().toLowerCase() : '');
    const cachedExtras = parseExtraUsernames(cached?.extra_usernames);

    let scamRow = findRowByIdentity(db, 'scammers', effUidHint, effUnHint, cachedExtras);
    if (!scamRow && effUidHint) {
      const extraCand = cachedExtras.length ? cachedExtras : [];
      scamRow = findRowByIdentity(db, 'scammers', null, effUnHint, extraCand);
    }

    const guarRow = scamRow
      ? undefined
      : findRowByIdentity(db, 'guarantors', effUidHint, effUnHint, cachedExtras);

    const activeRow = scamRow || guarRow;
    const finalId =
      opts.userId ||
      (activeRow?.user_id ? Number(activeRow.user_id) : null) ||
      (cached?.user_id ? Number(cached.user_id) : null);
    const finalUn = (
      cleanUn ||
      (typeof cached?.username === 'string' ? cached.username : '') ||
      (typeof activeRow?.username === 'string' ? activeRow.username : '')
    )
      .trim()
      .replace(/^@+/, '')
      .toLowerCase();

    const rowOldUn =
      typeof activeRow?.username === 'string'
        ? activeRow.username.trim().replace(/^@+/, '').toLowerCase()
        : '';
    const extraUsernames = mergeAliases(
      finalUn,
      cachedExtras,
      parseExtraUsernames(activeRow?.extra_usernames),
      rowOldUn && rowOldUn !== finalUn ? rowOldUn : '',
    );

    const candidateNames = [
      opts.fullName || '',
      typeof cached?.full_name === 'string' ? cached.full_name : '',
      typeof activeRow?.full_name === 'string' ? activeRow.full_name : '',
    ];
    let finalName = candidateNames.find((n) => !isPlaceholderName(n, finalUn, finalId)) || '';
    if (!finalName) {
      finalName =
        candidateNames.find((n) => n.trim().length > 0)?.trim() ||
        (finalUn ? `@${finalUn}` : finalId ? `ID ${finalId}` : 'Неизвестный профиль');
    }

    const targetKey = buildTargetKey(finalId, finalUn);
    const trust = getVotesAndTrust(db, targetKey, finalId, finalUn, opts.viewerId ?? null);

    // Check vouch if neither scammer nor guarantor
    let vouchRecord: ProfileLookupResult['vouchRecord'] = null;
    if (!scamRow && !guarRow) {
      let vouchRow: Record<string, unknown> | undefined;
      if (finalId && finalId > 0) {
        vouchRow = db
          .prepare(`
            SELECT v.*, c.title AS catalog_title, c.owner_name, c.owner_username
            FROM guarantor_vouches v
            JOIN guarantor_catalogs c ON c.id = v.catalog_id
            WHERE v.target_user_id = ?
            ORDER BY v.id DESC LIMIT 1
          `)
          .get(finalId) as Record<string, unknown> | undefined;
      }
      if (!vouchRow) {
        const unList = [finalUn, ...extraUsernames].filter(Boolean);
        for (const un of unList) {
          vouchRow = db
            .prepare(`
              SELECT v.*, c.title AS catalog_title, c.owner_name, c.owner_username
              FROM guarantor_vouches v
              JOIN guarantor_catalogs c ON c.id = v.catalog_id
              WHERE LOWER(v.target_username) = ?
              ORDER BY v.id DESC LIMIT 1
            `)
            .get(un) as Record<string, unknown> | undefined;
          if (vouchRow) break;
        }
      }
      if (vouchRow) {
        vouchRecord = {
          guarantorName: String(vouchRow.owner_name || 'Официальный гарант'),
          guarantorUsername: String(vouchRow.owner_username || ''),
          catalogTitle: String(vouchRow.catalog_title || 'Список рученников'),
          limitText: String(vouchRow.limit_text || 'По запросу'),
        };
      }
    }

    // PRO state
    const nowSec = Date.now() / 1000;
    let proRow: Record<string, unknown> | undefined;
    if (finalId && finalId > 0) {
      proRow = db
        .prepare('SELECT * FROM pro_profiles WHERE user_id = ? LIMIT 1')
        .get(finalId) as Record<string, unknown> | undefined;
    }
    const proActive = Boolean(
      proRow &&
        Number(proRow.pro_banned || 0) === 0 &&
        Number(proRow.expires_at || 0) > nowSec,
    );

    // Volunteer state
    let volunteer: ProfileLookupResult['volunteer'] = null;
    if (finalId && finalId > 0) {
      const vRow = db
        .prepare('SELECT approved_count, rep_earned, is_banned FROM volunteers WHERE user_id = ? LIMIT 1')
        .get(finalId) as { approved_count?: number; rep_earned?: number; is_banned?: number } | undefined;
      if (vRow && Number(vRow.is_banned || 0) === 0) {
        volunteer = {
          active: true,
          approvedCount: Number(vRow.approved_count || 0),
          repEarned: Number(vRow.rep_earned || 0),
        };
      }
    }

    const checksCount = getChecksCount(db, targetKey, finalId, finalUn, opts.incrementCheck);

    let status: ProfileStatusKind = 'unverified';
    let statusLabel = 'Непроверенный профиль';
    let statusDescription = 'В базе скамеров не обнаружен. Для крупных сделок используйте официального гаранта.';

    let scamRecord: ProfileLookupResult['scamRecord'] = null;
    let guarantorRecord: ProfileLookupResult['guarantorRecord'] = null;

    if (scamRow) {
      const eType = scamRow.entry_type === 'suspicious' ? 'suspicious' : 'scammer';
      status = eType;
      if (eType === 'suspicious') {
        statusLabel = 'Подозрительный профиль';
        statusDescription = 'Профиль отмечен как подозрительный. Сделки возможны только через официального гаранта.';
      } else {
        statusLabel = `Подтверждённый скамер #${Number(scamRow.id)}`;
        statusDescription = 'Пользователь занесён в антискам-базу. Не переводите средства без проверки.';
      }
      scamRecord = {
        id: Number(scamRow.id),
        reason: String(scamRow.reason || 'Не указана'),
        damage: String(scamRow.damage || 'Не указан'),
        proof: String(scamRow.proof || ''),
        proofUrl: sanitizeSafeUrl(scamRow.proof_url),
        addedAt: String(scamRow.added_at || ''),
        entryType: eType,
      };
    } else if (guarRow) {
      const rType = guarRow.role_type === 'verified' ? 'verified' : 'guarantor';
      status = rType;
      statusLabel = rType === 'verified' ? 'Проверенный пользователь' : 'Официальный гарант';
      statusDescription =
        rType === 'verified'
          ? 'Статус подтверждён администрацией KrakazeSkamBase.'
          : 'Официальный гарант проекта KrakazeSkamBase.';
      guarantorRecord = {
        id: Number(guarRow.id),
        note: String(guarRow.note || ''),
        proofUrl: sanitizeSafeUrl(guarRow.proof_url),
        addedAt: String(guarRow.added_at || ''),
        roleType: rType,
      };
    } else if (vouchRecord) {
      status = 'vouched';
      statusLabel = 'Под поручительством';
      statusDescription = `За пользователя поручился гарант ${vouchRecord.guarantorName}.`;
    }

    if (opts.incrementCheck && opts.checkerId) {
      const resType = status;
      db.prepare(`
        INSERT INTO check_logs (checker_id, query_text, is_scammer, result_type, checked_at)
        VALUES (?, ?, ?, ?, ?)
      `).run(
        opts.checkerId,
        opts.rawQuery || String(finalId || finalUn),
        status === 'scammer' ? 1 : 0,
        resType,
        formatRuNow(),
      );
    }

    const isPremium =
      typeof opts.isPremiumHint === 'boolean'
        ? opts.isPremiumHint
        : Number(cached?.is_premium || 0) === 1;

    return {
      found: Boolean(scamRow || guarRow || vouchRecord || cached || finalId),
      query: opts.rawQuery,
      targetKey,
      userId: finalId,
      username: finalUn,
      extraUsernames,
      fullName: finalName,
      avatarUrl: opts.avatarUrl,
      isPremium,
      status,
      statusLabel,
      statusDescription,
      trustScore: trust.trustScore,
      likes: trust.likes,
      dislikes: trust.dislikes,
      viewerVote: trust.viewerVote,
      hideReputation: Boolean(proActive && Number(proRow?.hide_reputation || 0) === 1),
      hideVoteButtons: Boolean(proActive && Number(proRow?.hide_vote_buttons || 0) === 1),
      checksCount,
      reportDeepLink: buildReportDeepLink(finalId, finalUn),
      scamRecord,
      guarantorRecord,
      vouchRecord,
      pro: {
        active: proActive,
        expiresAt: Number(proRow?.expires_at || 0),
        prefix: proActive ? String(proRow?.prefix || '') : '',
        emojiChar: proActive ? String(proRow?.emoji_char || '') : '',
        bgType: proActive ? String(proRow?.bg_type || 'none') : 'none',
        bgValue: proActive ? String(proRow?.bg_value || '') : '',
      },
      volunteer,
    };
  } finally {
    db.close();
  }
}

export function castVoteOnce(
  dbPath: string,
  opts: {
    targetKey: string;
    voterId: number;
    voteType: 'like' | 'dislike';
    userId?: number | null;
    username?: string;
    fullName?: string;
  },
): {
  recorded: boolean;
  likes: number;
  dislikes: number;
  trustScore: number;
  viewerVote: 'like' | 'dislike' | null;
} {
  const db = openDb(dbPath);
  try {
    const existing = db
      .prepare('SELECT id, vote_type FROM user_votes WHERE target_key = ? AND voter_id = ? LIMIT 1')
      .get(opts.targetKey, opts.voterId) as { id?: number; vote_type?: string } | undefined;

    let recorded = false;
    if (!existing) {
      db.prepare(`
        INSERT INTO user_votes (target_key, voter_id, vote_type, voted_at)
        VALUES (?, ?, ?, ?)
      `).run(opts.targetKey, opts.voterId, opts.voteType, formatRuNow());
      recorded = true;
    }

    const uid = opts.userId ?? (opts.targetKey.startsWith('id:') ? Number(opts.targetKey.slice(3)) || null : null);
    const un =
      opts.username || (opts.targetKey.startsWith('un:') ? opts.targetKey.slice(3) : '');

    const trust = getVotesAndTrust(db, opts.targetKey, uid, un, opts.voterId);

    // Auto-mark suspicious if trust < 10 and not protected/exempt
    if (recorded && trust.trustScore < 10 && !trust.suspiciousExempt) {
      const existingScam = findRowByIdentity(db, 'scammers', uid, un, []);
      const existingGuar = findRowByIdentity(db, 'guarantors', uid, un, []);
      if (!existingScam && !existingGuar) {
        const dispName =
          (opts.fullName || '').trim() || (un ? `@${un}` : uid ? `ID ${uid}` : 'Подозрительный профиль');
        try {
          db.prepare(`
            INSERT INTO scammers (user_id, username, extra_usernames, full_name, reason, proof, proof_url, proof_media_json, damage, added_by, added_at, entry_type)
            VALUES (?, ?, '', ?, ?, ?, '', '[]', ?, 0, ?, 'suspicious')
          `).run(
            uid,
            un,
            dispName,
            `Низкий рейтинг доверенности (${trust.trustScore}/100)`,
            'Автоматически по рейтингу доверенности (<10)',
            'Подозрительный профиль',
            formatRuNow(),
          );
        } catch {
          // Ignore unique constraint race
        }
      }
    }

    return {
      recorded,
      likes: trust.likes,
      dislikes: trust.dislikes,
      trustScore: trust.trustScore,
      viewerVote: trust.viewerVote,
    };
  } finally {
    db.close();
  }
}

export function getDbQuickStats(dbPath: string): { scammers: number; guarantors: number; checks: number } {
  const db = openDb(dbPath);
  try {
    const s = db.prepare('SELECT COUNT(*) AS c FROM scammers').get() as { c: number };
    const g = db.prepare('SELECT COUNT(*) AS c FROM guarantors').get() as { c: number };
    const ch = db.prepare('SELECT COALESCE(SUM(checks_count), 0) AS c FROM profile_search_counts').get() as {
      c: number;
    };
    return {
      scammers: Number(s?.c || 0),
      guarantors: Number(g?.c || 0),
      checks: Number(ch?.c || 0),
    };
  } finally {
    db.close();
  }
}
