import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

import { messages, type Locale, type MessageKey } from './messages';

interface I18nValue {
  readonly locale: Locale;
  readonly setLocale: (locale: Locale) => void;
  readonly t: (key: MessageKey) => string;
}

const STORAGE_KEY = 'civic-nexus.admin.locale';
const I18nContext = createContext<I18nValue | null>(null);

/** Read the persisted locale, falling back to English when storage is blocked. */
function readStoredLocale(): Locale {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === 'kn' ? 'kn' : 'en';
  } catch {
    return 'en';
  }
}

/** Provides the active locale and a typed translation lookup. */
export function LocaleProvider({ children }: { children: ReactNode }): React.JSX.Element {
  const [locale, setLocaleState] = useState<Locale>(readStoredLocale);

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Storage can be unavailable (private mode); the choice stays session-only.
    }
  }, []);

  const t = useCallback((key: MessageKey) => messages[locale][key], [locale]);
  const value = useMemo<I18nValue>(() => ({ locale, setLocale, t }), [locale, setLocale, t]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

/** Access the locale and translation helper. Must be used inside LocaleProvider. */
export function useI18n(): I18nValue {
  const value = useContext(I18nContext);
  if (value === null) {
    throw new Error('useI18n must be used inside <LocaleProvider>');
  }
  return value;
}
