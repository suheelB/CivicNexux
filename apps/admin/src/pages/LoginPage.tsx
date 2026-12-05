import { useI18n } from '../i18n/LocaleProvider';
import { messages, type Locale } from '../i18n/messages';

const LANGUAGE_OPTIONS: readonly Locale[] = ['en', 'kn'];

/**
 * Sign-in placeholder for authority staff.
 *
 * The form is intentionally inert in chunk 0: the authority API and session
 * handling land in a later chunk. Inputs are rendered so the layout, labels and
 * both languages can be reviewed.
 */
export function LoginPage(): React.JSX.Element {
  const { locale, setLocale, t } = useI18n();

  return (
    <main className="page">
      <section className="panel" aria-labelledby="login-title">
        <header className="brand">
          <span className="brand-mark" aria-hidden="true">
            CN
          </span>
          <div>
            <p className="brand-name">{messages[locale].appName}</p>
            <p className="brand-tagline">{t('tagline')}</p>
          </div>
        </header>

        <h1 id="login-title" className="title">
          {t('loginTitle')}
        </h1>
        <p className="subtitle">{t('loginSubtitle')}</p>

        <form
          className="form"
          onSubmit={(event) => {
            // No auth endpoint yet; keep the page from navigating.
            event.preventDefault();
          }}
        >
          <label className="field">
            <span>{t('emailLabel')}</span>
            <input type="email" name="email" autoComplete="username" />
          </label>

          <label className="field">
            <span>{t('passwordLabel')}</span>
            <input type="password" name="password" autoComplete="current-password" />
          </label>

          <button type="submit" className="primary" disabled>
            {t('signIn')}
          </button>
        </form>

        <p className="notice" role="status">
          {t('signInPending')}
        </p>

        <footer className="footer">
          <span>{t('footer')}</span>
          <div className="languages" role="group" aria-label={t('languageSwitch')}>
            <span className="languages-label">{t('languageLabel')}</span>
            {LANGUAGE_OPTIONS.map((option) => (
              <button
                key={option}
                type="button"
                className={option === locale ? 'lang is-active' : 'lang'}
                aria-pressed={option === locale}
                onClick={() => setLocale(option)}
              >
                {messages[option][option === 'en' ? 'english' : 'kannada']}
              </button>
            ))}
          </div>
        </footer>
      </section>
    </main>
  );
}
