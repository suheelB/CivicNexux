import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';

import { LocaleProvider } from './i18n/LocaleProvider';
import { LoginPage } from './pages/LoginPage';

/**
 * Root component. Wires the query cache and the locale provider so every page
 * has both data access and translations.
 */
export function App(): React.JSX.Element {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            retry: 1,
            staleTime: 30_000,
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <LocaleProvider>
        <LoginPage />
      </LocaleProvider>
    </QueryClientProvider>
  );
}
