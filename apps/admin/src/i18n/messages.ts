/**
 * Message catalogs for the admin dashboard.
 *
 * Kannada is a first-class language: every key exists in both `en` and `kn`.
 * Strings marked TODO(kn-review) need a native speaker's review before release.
 */

export type Locale = 'en' | 'kn';

const en = {
  appName: 'Civic Nexus',
  tagline: 'Davanagere City Corporation · complaint management',
  loginTitle: 'Authority sign in',
  loginSubtitle: 'Review complaints, update status and close cases for your ward.',
  emailLabel: 'Email',
  passwordLabel: 'Password',
  signIn: 'Sign in',
  signInPending:
    'Sign-in is not connected yet. The authority API arrives in a later chunk.',
  languageLabel: 'Language',
  languageSwitch: 'Change language',
  english: 'English',
  kannada: 'ಕನ್ನಡ',
  footer: '45 wards · Davanagere, Karnataka',
} as const;

export type MessageKey = keyof typeof en;

const kn: Record<MessageKey, string> = {
  appName: 'ಸಿವಿಕ್ ನೆಕ್ಸಸ್', // TODO(kn-review)
  tagline: 'ದಾವಣಗೆರೆ ಮಹಾನಗರ ಪಾಲಿಕೆ · ದೂರು ನಿರ್ವಹಣೆ',
  loginTitle: 'ಅಧಿಕಾರಿ ಪ್ರವೇಶ',
  loginSubtitle: 'ನಿಮ್ಮ ವಾರ್ಡ್‌ನ ದೂರುಗಳನ್ನು ಪರಿಶೀಲಿಸಿ, ಸ್ಥಿತಿ ನವೀಕರಿಸಿ ಮತ್ತು ಪ್ರಕರಣಗಳನ್ನು ಮುಚ್ಚಿ.',
  emailLabel: 'ಇಮೇಲ್',
  passwordLabel: 'ಗುಪ್ತಪದ',
  signIn: 'ಪ್ರವೇಶಿಸಿ',
  signInPending: 'ಪ್ರವೇಶ ಇನ್ನೂ ಸಂಪರ್ಕಗೊಂಡಿಲ್ಲ. ಅಧಿಕಾರಿ API ಮುಂದಿನ ಹಂತದಲ್ಲಿ ಬರುತ್ತದೆ.', // TODO(kn-review)
  languageLabel: 'ಭಾಷೆ',
  languageSwitch: 'ಭಾಷೆ ಬದಲಿಸಿ',
  english: 'ಇಂಗ್ಲಿಷ್',
  kannada: 'ಕನ್ನಡ',
  footer: '45 ವಾರ್ಡ್‌ಗಳು · ದಾವಣಗೆರೆ, ಕರ್ನಾಟಕ',
};

/** Translation lookup table, keyed by locale. */
export const messages: Record<Locale, Record<MessageKey, string>> = { en, kn };
