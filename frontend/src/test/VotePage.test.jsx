import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import api from '../api/client';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';
import VotePage from '../pages/VotePage';

vi.mock('../api/client', async () => {
  const actual = await vi.importActual('../api/client');
  return {
    ...actual,
    default: {
      get: vi.fn(),
      post: vi.fn(),
    },
  };
});

describe('VotePage submission flow', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('loads anonymous bipolar survey, reviews, submits vote, and stores token', async () => {
    const user = userEvent.setup();
    api.get.mockImplementation((url) => {
      if (url === '/surveys/5') {
        return Promise.resolve({
          data: {
            survey: {
              id: 5,
              title: 'Sondage Travail',
              status: 'published',
              is_anonymous: true,
              questions: [
                {
                  id: 50,
                  text: 'Votre préférence ?',
                  question_type: 'bipolar',
                  is_required: true,
                  left_label: 'Télétravail',
                  right_label: 'Présentiel',
                  scale_min: 0,
                  scale_max: 100,
                  options: [],
                },
              ],
            },
          },
        });
      }
      return Promise.resolve({ data: { has_participated: false } });
    });

    api.post.mockResolvedValueOnce({
      data: {
        response: { id: 1, survey_id: 5 },
        participation_token: 'anon-tok-xyz',
      },
    });

    render(
      <MemoryRouter initialEntries={['/surveys/5/vote']}>
        <ToastProvider>
          <AuthProvider>
            <Routes>
              <Route path="/surveys/:id/vote" element={<VotePage />} />
            </Routes>
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText('Votre avis compte !')).toBeInTheDocument();
    expect(screen.getByText('Sondage anonyme')).toBeInTheDocument();

    const slider = screen.getByRole('slider');
    fireEvent.keyDown(slider, { key: 'End' });
    expect(slider).toHaveAttribute('aria-valuenow', '100');

    await user.type(screen.getByLabelText(/Pourquoi ce choix/), 'Collaboration directe');
    await user.click(screen.getByRole('button', { name: /Soumettre mon vote/i }));

    expect(await screen.findByText('Vérifiez vos réponses')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Confirmer et envoyer/i }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        '/surveys/5/responses',
        {
          answers: [
            {
              question_id: 50,
              numeric_value: 100,
              explanation: 'Collaboration directe',
            },
          ],
        },
        { headers: {} }
      );
    });

    expect(await screen.findByText('Merci pour votre participation !')).toBeInTheDocument();
    expect(localStorage.getItem('polaris_participation_token_5')).toBe('anon-tok-xyz');
  });
});
