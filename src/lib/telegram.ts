import type { ThemeMode } from '../types';

export interface TelegramWebAppUserPreview {
  id: number;
  first_name: string;
  last_name?: string;
  username?: string;
  photo_url?: string;
  is_premium?: boolean;
}

interface TelegramWebAppInstance {
  initData?: string;
  initDataUnsafe?: {
    user?: TelegramWebAppUserPreview;
  };
  colorScheme?: 'light' | 'dark';
  ready?: () => void;
  expand?: () => void;
  setHeaderColor?: (color: string) => void;
  setBackgroundColor?: (color: string) => void;
  openTelegramLink?: (url: string) => void;
  openLink?: (url: string) => void;
  HapticFeedback?: {
    impactOccurred?: (style: 'light' | 'medium' | 'heavy' | 'rigid' | 'soft') => void;
    selectionChanged?: () => void;
    notificationOccurred?: (type: 'error' | 'success' | 'warning') => void;
  };
  onEvent?: (eventType: string, cb: () => void) => void;
  offEvent?: (eventType: string, cb: () => void) => void;
}

declare global {
  interface Window {
    Telegram?: {
      WebApp?: TelegramWebAppInstance;
    };
  }
}

export function getTelegramWebApp(): TelegramWebAppInstance | null {
  if (typeof window === 'undefined') return null;
  return window.Telegram?.WebApp ?? null;
}

export function getTelegramInitData(): string {
  return getTelegramWebApp()?.initData || '';
}

export function getInitialThemeMode(): ThemeMode {
  if (typeof window !== 'undefined') {
    const saved = window.localStorage.getItem('krakaze_theme');
    if (saved === 'light' || saved === 'dark') {
      return saved;
    }
    const tgScheme = getTelegramWebApp()?.colorScheme;
    if (tgScheme === 'dark' || tgScheme === 'light') {
      return tgScheme;
    }
    if (window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
      return 'dark';
    }
  }
  return 'light';
}

export function syncTelegramChromeTheme(theme: ThemeMode): void {
  const tg = getTelegramWebApp();
  if (!tg) return;
  const bg = theme === 'dark' ? '#070a12' : '#eef3fb';
  try {
    tg.setHeaderColor?.(bg);
    tg.setBackgroundColor?.(bg);
  } catch {
    // Some older Telegram clients ignore custom hex colors
  }
}

export function triggerHaptic(kind: 'selection' | 'light' | 'success' | 'error' = 'selection'): void {
  const hf = getTelegramWebApp()?.HapticFeedback;
  if (!hf) return;
  try {
    if (kind === 'selection') {
      hf.selectionChanged?.();
    } else if (kind === 'light') {
      hf.impactOccurred?.('light');
    } else {
      hf.notificationOccurred?.(kind);
    }
  } catch {
    // Ignore outside Telegram
  }
}

export function tryOpenInTelegramWebApp(url: string): boolean {
  const tg = getTelegramWebApp();
  if (tg?.openTelegramLink && url.startsWith('https://t.me/')) {
    try {
      tg.openTelegramLink(url);
      return true;
    } catch {
      return false;
    }
  }
  if (tg?.openLink) {
    try {
      tg.openLink(url);
      return true;
    } catch {
      return false;
    }
  }
  return false;
}
