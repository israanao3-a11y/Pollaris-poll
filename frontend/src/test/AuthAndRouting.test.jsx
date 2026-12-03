import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import api from '../api/client';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';
import ProtectedRoute from '../components/ProtectedRoute';
import LandingPage from '../pages/LandingPage';
import LoginPage from '../pages/LoginPage';
import RegisterPage from '../pages/RegisterPage';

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

function renderWithProviders(initialEntries) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <div>Tableau de bord privé</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>
  );
}

describe('Navigation, protected routes, and auth forms', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockResolvedValue({
      data: {
        users: 0,
        production: { surveys: 0, votes: 0 },
        demo: { surveys: 0, votes: 0 },
      },
    });
  });

  it('redirects unauthenticated users from /dashboard to /login', async () => {
    renderWithProviders(['/dashboard']);
    expect(await screen.findByRole('heading', { name: 'Se connecter' })).toBeInTheDocument();
  });

  it('renders landing tagline and public API stats', async () => {
    api.get.mockResolvedValueOnce({
      data: {
        users: 4,
        production: { surveys: 2, votes: 15 },
        demo: { surveys: 1, votes: 3 },
      },
    });
    renderWithProviders(['/']);
    expect(screen.getByText(/Beyond Opinions\./i)).toBeInTheDocument();
    expect(screen.getByText(/Discover Perspectives\./i)).toBeInTheDocument();
    expect(await screen.findByText('15')).toBeInTheDocument();
    expect(screen.getByText(/Données de démonstration comptées séparément/i)).toBeInTheDocument();
  });

  it('validates login form and displays API errors', async () => {
    const user = userEvent.setup();
    api.post.mockRejectedValueOnce({
      response: { data: { error: { message: 'Invalid email or password.' } } },
    });

    renderWithProviders(['/login']);
    await user.click(screen.getByRole('button', { name: 'Se connecter' }));
    expect(
      screen.getByText('Veuillez saisir votre adresse e-mail et votre mot de passe.')
    ).toBeInTheDocument();

    await user.type(screen.getByLabelText('Adresse e-mail'), 'test@example.com');
    await user.type(screen.getByLabelText('Mot de passe'), 'WrongPass123');
    await user.click(screen.getByRole('button', { name: 'Se connecter' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password.');
  });

  it('validates register form and submits valid payload', async () => {
    const user = userEvent.setup();
    api.post.mockResolvedValueOnce({
      data: {
        access_token: 'jwt-token',
        user: { id: 1, username: 'Nadia', email: 'nadia@example.com' },
      },
    });

    renderWithProviders(['/register']);
    await user.type(screen.getByLabelText("Nom d'utilisateur"), 'Na');
    await user.click(screen.getByRole('button', { name: "S'inscrire" }));
    expect(screen.getByRole('alert')).toHaveTextContent('au moins 3 caractères');

    await user.clear(screen.getByLabelText("Nom d'utilisateur"));
    await user.type(screen.getByLabelText("Nom d'utilisateur"), 'Nadia');
    await user.type(screen.getByLabelText('Adresse e-mail'), 'nadia@example.com');
    await user.type(screen.getByLabelText(/Mot de passe/), 'StrongPass123');
    await user.click(screen.getByRole('button', { name: "S'inscrire" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/auth/register', {
        username: 'Nadia',
        email: 'nadia@example.com',
        password: 'StrongPass123',
      });
    });
    expect(await screen.findByText('Tableau de bord privé')).toBeInTheDocument();
  });
});
