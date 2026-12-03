import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BarChart3, FileBadge2, Swords } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import AppShell from '../components/layout/AppShell';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import EmptyState from '../components/ui/EmptyState';
import ErrorState from '../components/ui/ErrorState';
import Loader from '../components/ui/Loader';
import { formatSurveyStatusFr } from '../utils/formatters';

export default function AnalyticsIndexPage() {
  const [surveys, setSurveys] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadSurveys = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/users/me/surveys');
      setSurveys(res.data.surveys || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSurveys();
  }, [loadSurveys]);

  return (
    <AppShell>
      <div className="mb-8">
        <h1 className="text-2xl sm:text-3xl font-bold text-white">Analytiques</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Sélectionnez un sondage pour accéder à ses résultats, son consensus et son passeport PDF.
        </p>
      </div>

      {loading ? (
        <Loader label="Chargement de vos sondages..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadSurveys} />
      ) : surveys.length === 0 ? (
        <EmptyState
          title="Aucun sondage à analyser"
          description="Créez et publiez un sondage pour consulter ses statistiques."
          action={
            <Link to="/create">
              <Button>Créer un sondage</Button>
            </Link>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {surveys.map((survey) => (
            <Card key={survey.id} className="space-y-4">
              <div>
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="text-xs font-medium text-violet-soft">
                    {formatSurveyStatusFr(survey.status)}
                  </span>
                  <span className="text-xs text-ink-muted">
                    {survey.response_count ?? 0} participant(s)
                  </span>
                </div>
                <h2 className="text-lg font-semibold text-white">{survey.title}</h2>
              </div>
              <div className="flex flex-wrap gap-2">
                <Link to={`/surveys/${survey.id}/results`}>
                  <Button size="sm">
                    <BarChart3 className="w-4 h-4" />
                    Résultats
                  </Button>
                </Link>
                <Link to={`/surveys/${survey.id}/battle`}>
                  <Button variant="secondary" size="sm">
                    <Swords className="w-4 h-4" />
                    Bataille
                  </Button>
                </Link>
                <Link to={`/surveys/${survey.id}/decision-passport`}>
                  <Button variant="secondary" size="sm">
                    <FileBadge2 className="w-4 h-4" />
                    Passeport
                  </Button>
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </AppShell>
  );
}
