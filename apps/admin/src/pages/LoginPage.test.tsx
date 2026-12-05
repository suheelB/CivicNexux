import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { App } from '../App';

describe('login placeholder', () => {
  it('renders the English copy by default', () => {
    render(<App />);

    expect(screen.getByText('Civic Nexus')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Authority sign in' })).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeDisabled();
  });

  it('switches every label to Kannada and back', async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: 'ಕನ್ನಡ' }));

    expect(screen.getByText('ಸಿವಿಕ್ ನೆಕ್ಸಸ್')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'ಅಧಿಕಾರಿ ಪ್ರವೇಶ' })).toBeInTheDocument();
    expect(screen.getByLabelText('ಇಮೇಲ್')).toBeInTheDocument();
    expect(screen.getByText('45 ವಾರ್ಡ್‌ಗಳು · ದಾವಣಗೆರೆ, ಕರ್ನಾಟಕ')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'English' }));

    expect(screen.getByRole('heading', { name: 'Authority sign in' })).toBeInTheDocument();
  });
});
