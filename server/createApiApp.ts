import 'dotenv/config';
import express from 'express';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  castVoteOnce,
  exportCleanSnapshotBuffer,
  getDbQuickStats,
  initDbSchema,
  parseTargetQuery,
  resolveTargetProfile,
  upsertUserCache,
} from './db.ts';
import { FirestoreDatabaseSync } from './firebaseSync.ts';
import { verifyTelegramInitData } from './telegramAuth.ts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, '..');

const DB_PATH = process.env.SQLITE_DB_PATH
  ? path.resolve(ROOT_DIR, process.env.SQLITE_DB_PATH)
  : path.join(os.tmpdir(), 'krakaze_base.db');
const BOT_HOST = (process.env.BOT_HOST || 'https://bot-1793284064-7698-black-kot198.bothost.tech').trim();
const BOT_TOKEN = (process.env.BOT_TOKEN || '').trim();

const firestoreSync = new FirestoreDatabaseSync(ROOT_DIR, DB_PATH);
let bootstrapPromise: Promise<void> | null = null;
let schemaReady = false;

async function ensureDatabaseReady(): Promise<void> {
  if (schemaReady) return;
  if (!bootstrapPromise) {
    bootstrapPromise = (async () => {
      if (firestoreSync.isConfigured()) {
        await firestoreSync.pullLatest(true);
      }
      initDbSchema(DB_PATH);
      schemaReady = true;
    })().finally(() => {
      bootstrapPromise = null;
    });
  }
  await bootstrapPromise;
}

let syncTimer: ReturnType<typeof setTimeout> | null = null;
function scheduleCloudPush(): void {
  firestoreSync.markDirty();
  if (syncTimer) clearTimeout(syncTimer);
  syncTimer = setTimeout(async () => {
    const buf = exportCleanSnapshotBuffer(DB_PATH);
    if (buf) {
      await firestoreSync.pushSnapshot(buf);
    }
  }, 4000);
}

export function createApiApp(): express.Express {
  const app = express();
  app.use(express.json({ limit: '1mb' }));

  app.use('/assets/aistudio', (req, res, next) => {
    const lower = req.path.toLowerCase();
    if (lower.endsWith('.json') || lower.endsWith('.py') || !lower.includes('.')) {
      res.status(404).end();
      return;
    }
    next();
  });

  app.get('/api/health', async (_req, res) => {
    await ensureDatabaseReady();
    if (firestoreSync.isConfigured()) {
      const pulled = await firestoreSync.pullLatest(false);
      if (pulled) initDbSchema(DB_PATH);
    }
    const stats = getDbQuickStats(DB_PATH);
    res.json({
      ok: true,
      botHost: BOT_HOST,
      firestoreConfigured: firestoreSync.isConfigured(),
      firestoreConnected: firestoreSync.isConnected(),
      botTokenConfigured: Boolean(BOT_TOKEN),
      syncError: firestoreSync.getLastError(),
      stats,
    });
  });

  app.get('/api/search', async (req, res) => {
    await ensureDatabaseReady();
    const rawQuery = typeof req.query.q === 'string' ? req.query.q : '';
    const parsed = parseTargetQuery(rawQuery);
    if (!parsed.ok) {
      res.status(400).json({ ok: false, error: parsed.error || 'Некорректный запрос' });
      return;
    }

    if (firestoreSync.isConfigured()) {
      const pulled = await firestoreSync.pullLatest(false);
      if (pulled) initDbSchema(DB_PATH);
    }

    const statsBefore = getDbQuickStats(DB_PATH);
    if (!firestoreSync.isConfigured() && statsBefore.scammers === 0 && statsBefore.guarantors === 0) {
      res.status(503).json({
        ok: false,
        error: 'База данных не подключена к Firestore. Добавьте FIREBASE_SERVICE_ACCOUNT_JSON в настройки сервера.',
      });
      return;
    }

    const initDataHeader = req.header('x-telegram-init-data');
    const auth = verifyTelegramInitData(initDataHeader, BOT_TOKEN);
    const viewerId = auth.ok && auth.user ? auth.user.id : null;
    if (auth.ok && auth.user) {
      upsertUserCache(DB_PATH, auth.user);
    }

    const previewOnly = req.query.preview === '1';
    const result = resolveTargetProfile(DB_PATH, {
      userId: parsed.userId,
      username: parsed.username,
      rawQuery: rawQuery.trim(),
      incrementCheck: !previewOnly,
      checkerId: viewerId ?? 0,
      viewerId,
    });

    if (!previewOnly && firestoreSync.isConfigured()) {
      if (process.env.VERCEL) {
        const snap = exportCleanSnapshotBuffer(DB_PATH);
        if (snap) await firestoreSync.pushSnapshot(snap);
      } else {
        scheduleCloudPush();
      }
    }

    res.json({ ok: true, result });
  });

  app.get('/api/profile', async (req, res) => {
    await ensureDatabaseReady();
    const initDataHeader = req.header('x-telegram-init-data');
    const auth = verifyTelegramInitData(initDataHeader, BOT_TOKEN);
    if (!auth.ok || !auth.user) {
      res.status(auth.code === 'BOT_TOKEN_MISSING' ? 503 : 401).json({
        ok: false,
        code: auth.code || 'UNAUTHORIZED',
        error: auth.message || 'Требуется авторизация через Telegram.',
      });
      return;
    }

    if (firestoreSync.isConfigured()) {
      const pulled = await firestoreSync.pullLatest(false);
      if (pulled) initDbSchema(DB_PATH);
    }

    upsertUserCache(DB_PATH, auth.user);
    const fullName = [auth.user.first_name, auth.user.last_name].filter(Boolean).join(' ').trim();
    const profile = resolveTargetProfile(DB_PATH, {
      userId: auth.user.id,
      username: auth.user.username || '',
      fullName,
      avatarUrl: auth.user.photo_url,
      isPremiumHint: Boolean(auth.user.is_premium),
      rawQuery: String(auth.user.id),
      incrementCheck: false,
      viewerId: auth.user.id,
    });

    if (firestoreSync.isConfigured()) {
      if (process.env.VERCEL) {
        const snap = exportCleanSnapshotBuffer(DB_PATH);
        if (snap) await firestoreSync.pushSnapshot(snap);
      } else {
        scheduleCloudPush();
      }
    }

    res.json({ ok: true, profile });
  });

  app.post('/api/vote', async (req, res) => {
    await ensureDatabaseReady();
    const initDataHeader = req.header('x-telegram-init-data');
    const auth = verifyTelegramInitData(initDataHeader, BOT_TOKEN);
    if (!auth.ok || !auth.user) {
      res.status(auth.code === 'BOT_TOKEN_MISSING' ? 503 : 401).json({
        ok: false,
        code: auth.code || 'UNAUTHORIZED',
        error: auth.message || 'Голосование доступно только внутри Telegram Mini App.',
      });
      return;
    }

    const body = req.body as {
      targetKey?: unknown;
      voteType?: unknown;
      userId?: unknown;
      username?: unknown;
      fullName?: unknown;
    };

    const targetKey = typeof body?.targetKey === 'string' ? body.targetKey.trim() : '';
    const voteType = body?.voteType;
    if (!targetKey || !/^(id:\d+|un:[a-z0-9_]{1,32})$/i.test(targetKey)) {
      res.status(400).json({ ok: false, error: 'Некорректный идентификатор профиля.' });
      return;
    }
    if (voteType !== 'like' && voteType !== 'dislike') {
      res.status(400).json({ ok: false, error: 'Некорректный тип оценки.' });
      return;
    }

    if (firestoreSync.isConfigured()) {
      const pulled = await firestoreSync.pullLatest(true);
      if (pulled) initDbSchema(DB_PATH);
    }

    const voteRes = castVoteOnce(DB_PATH, {
      targetKey,
      voterId: auth.user.id,
      voteType,
      userId: typeof body.userId === 'number' ? body.userId : null,
      username: typeof body.username === 'string' ? body.username : '',
      fullName: typeof body.fullName === 'string' ? body.fullName : '',
    });

    if (voteRes.recorded && firestoreSync.isConfigured()) {
      const snap = exportCleanSnapshotBuffer(DB_PATH);
      if (snap) {
        await firestoreSync.pushSnapshot(snap);
      }
    }

    res.json({ ok: true, ...voteRes });
  });

  return app;
}

export { ensureDatabaseReady };
