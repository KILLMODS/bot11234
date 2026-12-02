import { createHmac, timingSafeEqual } from 'node:crypto';

export interface TelegramWebAppUser {
  id: number;
  first_name: string;
  last_name?: string;
  username?: string;
  language_code?: string;
  is_premium?: boolean;
  photo_url?: string;
}

export interface VerifyInitDataResult {
  ok: boolean;
  code?: 'EMPTY' | 'BOT_TOKEN_MISSING' | 'INVALID_HASH' | 'EXPIRED' | 'NO_USER';
  message?: string;
  user?: TelegramWebAppUser;
  authDate?: number;
}

export function verifyTelegramInitData(
  initDataRaw: string | undefined,
  botToken: string | undefined,
  maxAgeSeconds = 86400,
): VerifyInitDataResult {
  const raw = (initDataRaw || '').trim();
  if (!raw) {
    return {
      ok: false,
      code: 'EMPTY',
      message: 'Откройте мини-приложение внутри Telegram, чтобы загрузить ваш профиль.',
    };
  }

  const token = (botToken || '').trim();
  if (!token) {
    return {
      ok: false,
      code: 'BOT_TOKEN_MISSING',
      message: 'Серверу не задана переменная BOT_TOKEN для проверки подписи Telegram.',
    };
  }

  const params = new URLSearchParams(raw);
  const hash = (params.get('hash') || '').trim().toLowerCase();
  if (!hash || !/^[a-f0-9]{64}$/.test(hash)) {
    return {
      ok: false,
      code: 'INVALID_HASH',
      message: 'Некорректная подпись сессии Telegram.',
    };
  }

  const pairs: string[] = [];
  for (const [key, value] of params.entries()) {
    if (key !== 'hash') {
      pairs.push(`${key}=${value}`);
    }
  }
  pairs.sort((a, b) => a.localeCompare(b));
  const dataCheckString = pairs.join('\n');

  const secretKey = createHmac('sha256', 'WebAppData').update(token).digest();
  const computedHex = createHmac('sha256', secretKey).update(dataCheckString).digest('hex');

  const expectedBuf = Buffer.from(computedHex, 'hex');
  const providedBuf = Buffer.from(hash, 'hex');
  if (expectedBuf.length !== providedBuf.length || !timingSafeEqual(expectedBuf, providedBuf)) {
    return {
      ok: false,
      code: 'INVALID_HASH',
      message: 'Подпись Telegram WebApp не прошла проверку.',
    };
  }

  const authDate = Number(params.get('auth_date') || '0');
  if (authDate > 0) {
    const nowSec = Math.floor(Date.now() / 1000);
    if (nowSec - authDate > maxAgeSeconds) {
      return {
        ok: false,
        code: 'EXPIRED',
        message: 'Сессия Telegram устарела. Перезапустите Mini App из бота.',
      };
    }
  }

  const userJson = params.get('user');
  if (!userJson) {
    return {
      ok: false,
      code: 'NO_USER',
      message: 'Telegram не передал данные пользователя.',
    };
  }

  try {
    const parsed = JSON.parse(userJson) as TelegramWebAppUser;
    if (!parsed || typeof parsed.id !== 'number' || parsed.id <= 0) {
      return {
        ok: false,
        code: 'NO_USER',
        message: 'Некорректный Telegram ID пользователя.',
      };
    }
    return {
      ok: true,
      user: parsed,
      authDate,
    };
  } catch {
    return {
      ok: false,
      code: 'NO_USER',
      message: 'Не удалось прочитать профиль Telegram.',
    };
  }
}
