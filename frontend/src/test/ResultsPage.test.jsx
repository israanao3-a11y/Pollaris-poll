import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import api from '../api/client';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';
import ResultsPage from '../pages/ResultsPage';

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

function renderResults() {
  return render(
    <MemoryRouter initialEntries={['/surveys/7/results']}>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="/surveys/:id/results" element={<ResultsPage />} />
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>
  );
}

describe('ResultsPage rendering and blind permission state', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders overview chart cards, consensus classification, and key stats from API', async () => {
    api.get.mockImplementation((url) => {
      if (url === '/surveys/7/results') {
        return Promise.resolve({
          data: {
            survey: { id: 7, title: 'Qualité de vie', status: 'published', creator_id: 2 },
            total_responses: 12,
            participation_over_time: [{ date: '2026-12-03', count: 12 }],
            questions: [
              {
                question_id: 71,
                text: 'Équilibre pro/perso',
                question_type: 'bipolar',
                left_label: 'Télétravail',
                right_label: 'Bureau',
                scale_min: 0,
                scale_max: 100,
                stats: {
                  n: 12,
                  mean: 64.5,
                  median: 66,
                  std_dev: 11.2,
                  min: 40,
                  max: 85,
                  midpoint: 50,
                  histogram: [
                    { bin_start: 0, bin_end: 10, count: 0, percentage: 0 },
                    { bin_start: 50, bin_end: 60, count: 6, percentage: 50 },
                  ],
                  distribution: {
                    left_count: 2,
                    center_count: 1,
                    right_count: 9,
                    left_percentage: 16.7,
                    center_percentage: 8.3,
                    right_percentage: 75.0,
                  },
                },
              },
            ],
          },
        });
      }
      if (url === '/surveys/7/consensus') {
        return Promise.resolve({
          data: {
            overall_score: 78,
            overall_classification: 'high',
            questions: [
              {
                question_id: 71,
                text: 'Équilibre pro/perso',
                score: 78,
                classification: 'high',
                interpretation: 'High consensus (78/100).',
                polarization: { status: 'insufficient_data', note: 'Need 30', bimodality_coefficient: null },
              },
            ],
          },
        });
      }
      return Promise.resolve({
        data: { status: 'only_one_wave', message: 'Une seule vague', participation_evolution: [] },
      });
    });

    renderResults();

    expect(await screen.findByText('Résultats du sondage')).toBeInTheDocument();
    expect(screen.getByText('Distribution des réponses')).toBeInTheDocument();
    expect(screen.getByText('Indicateur de consensus')).toBeInTheDocument();
    expect(screen.getByText('78%')).toBeInTheDocument();
    expect(screen.getByText('Bon consensus')).toBeInTheDocument();
    expect(screen.getByText('64.5')).toBeInTheDocument();
    expect(screen.getByText('11.2')).toBeInTheDocument();
  });

  it('displays clear blind-survey explanation when API returns 403 BLIND_RESULTS_HIDDEN', async () => {
    api.get.mockRejectedValue({
      response: {
        status: 403,
        data: { error: { code: 'BLIND_RESULTS_HIDDEN', message: 'Hidden' } },
      },
    });

    renderResults();

    expect(
      await screen.findByText('Résultats masqués (Sondage aveugle)')
    ).toBeInTheDocument();
  });
});
