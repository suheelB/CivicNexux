# Kannada strings awaiting native review

Every string below is real Kannada Unicode but has not yet been reviewed by a
native Kannada speaker. `TODO(kn-review)` in code and translations refers to this
list. Remove entries once reviewed and approved.

| Key | Current Kannada | Where | Notes |
| --- | --- | --- | --- |
| `appName` | ಸಿವಿಕ್ ನೆಕ್ಸಸ್ | `apps/mobile/lib/l10n/app_kn.arb`, `apps/admin/src/i18n/messages.ts` | Product name transliteration; confirm with the branding decision |
| `tagline` | ದಾವಣಗೆರೆ, ಕರ್ನಾಟಕಕ್ಕಾಗಿ ನಾಗರಿಕ ದೂರುಗಳು | `apps/mobile/lib/l10n/app_kn.arb` | Wording review |
| `scopeNote` | ದಾವಣಗೆರೆ ಮಹಾನಗರ ಪಾಲಿಕೆ · 45 ವಾರ್ಡ್‌ಗಳು | `apps/mobile/lib/l10n/app_kn.arb`, `apps/admin/src/i18n/messages.ts` | Confirm official corporation name and ward abbreviation |
| `signInPending` | ಪ್ರವೇಶ ಇನ್ನೂ ಸಂಪರ್ಕಗೊಂಡಿಲ್ಲ. ಅಧಿಕಾರಿ API ಮುಂದಿನ ಹಂತದಲ್ಲಿ ಬರುತ್ತದೆ. | `apps/admin/src/i18n/messages.ts` | Temporary placeholder copy |
| chunk 8 UI strings | see `app_kn.arb` | `apps/mobile/lib/l10n/app_kn.arb` | Consent notice, OTP screens, home, settings and API error messages added in chunk 8; all need a native pass |
| `errorOtpDelivery` | SMS ಕಳುಹಿಸಲಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ. | `apps/mobile/lib/l10n/app_kn.arb` | Confirm SMS terminology used by the corporation |
| chunk 9 report flow | see `app_kn.arb` | `apps/mobile/lib/l10n/app_kn.arb` | Category names, camera/GPS/permission messages, queue and AI-suggestion copy added in chunk 9 |
| chunk 10 tracking | see `app_kn.arb` | `apps/mobile/lib/l10n/app_kn.arb` | Complaint status and timeline event labels, upvote/reopen copy, nearby map, ward report card and update inbox added in chunk 10 |
| chunk 11 design gallery | see `app_kn.arb` | `apps/mobile/lib/l10n/app_kn.arb` | Gallery section names and the sample labels used to exercise the design system; the labels stand in for screen copy that arrives with the redesign |
| `homeWelcome` | ಸ್ವಾಗತ | `apps/mobile/lib/l10n/app_kn.arb` | Greeting on the home pill; confirm the corporation's preferred welcome wording |
| `gallerySectionAurora` | ಆರೋರಾ ಮತ್ತು ಬ್ರಾಂಡ್ | `apps/mobile/lib/l10n/app_kn.arb` | Added with the midnight-aurora refresh; "aurora" is transliterated |

Reviewer checklist:

- Correct Kannada script, no transliterated English where a Kannada word exists.
- Formal register suitable for a municipal service.
- Consistent terminology for "ward", "complaint", "authority", "severity".
- Strings that embed numbers/dates use `intl` placeholders, never string concatenation.
