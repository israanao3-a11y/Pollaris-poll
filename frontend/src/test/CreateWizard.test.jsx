import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import api, { TOKEN_STORAGE_KEY, USER_STORAGE_KEY } from '../api/client';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';
import CreateSurveyPage from '../pages/CreateSurveyPage';

vi.mock('../api/client', async () => {
  const actual = await vi.importActual('../api/client');
  return {
    ...actual,
    default: {
      get: vi.fn(),
      post: vi.fn(),
      put: vi.fn(),
      delete: vi.fn(),
    },
  };
});

describe('CreateSurveyPage wizard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem(TOKEN_STORAGE_KEY, 'fake-jwt');
    localStorage.setItem(
      USER_STORAGE_KEY,
      JSON.stringify({ id: 1, username: 'Nadia', email: 'nadia@example.com' })
    );
    api.get.mockResolvedValue({
      data: { user: { id: 1, username: 'Nadia', email: 'nadia@example.com' } },
    });
  });

  it('blocks empty title on step 1 and creates draft + bipolar question on step 3', async () => {
    const user = userEvent.setup();
    api.post
      .mockResolvedValueOnce({
        data: { survey: { id: 10, title: 'Mode hybride', status: 'draft' } },
      })
      .mockResolvedValueOnce({
        data: {
          question: {
            id: 99,
            text: 'Télétravail ou bureau ?',
            question_type: 'bipolar',
            is_required: true,
            left_label: 'Télétravail',
            right_label: 'Présentiel',
            scale_min: 0,
            scale_max: 100,
            options: [],
          },
        },
      });
    api.put.mockResolvedValue({
      data: { survey: { id: 10, title: 'Mode hybride', status: 'draft' } },
    });

    render(
      <MemoryRouter>
        <ToastProvider>
          <AuthProvider>
            <CreateSurveyPage />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    // Step 1 validation
    await user.click(screen.getByRole('button', { name: 'Suivant' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Veuillez saisir un titre');

    await user.type(screen.getByLabelText(/Titre du sondage/), 'Mode hybride');
    await user.click(screen.getByRole('button', { name: 'Suivant' }));

    // Step 2 -> Step 3
    expect(await screen.findByText(/Paramètres & types de questions/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Suivant' }));

    // Step 3: add question
    expect(await screen.findByText('Type de sondage')).toBeInTheDocument();
    await user.type(
      screen.getByLabelText(/Intitulé de la question/),
      'Télétravail ou bureau ?'
    );
    await user.click(screen.getByRole('button', { name: /Ajouter la question/i }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        '/surveys/10/questions',
        expect.objectContaining({
          text: 'Télétravail ou bureau ?',
          question_type: 'bipolar',
        })
      );
    });
    expect(await screen.findByText(/1\. Télétravail ou bureau \?/)).toBeInTheDocument();
  });
});
