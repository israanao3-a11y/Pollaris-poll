import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BarChart3, Lock, PlusCircle, Send, Trash2, Vote } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import AppShell from '../components/layout/AppShell';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import EmptyState from '../components/ui/EmptyState';
import ErrorState from '../components/ui/ErrorState';
import Loader from '../components/ui/Loader';
import { formatDateFr, formatSurveyStatusFr } from '../utils/formatters';

export default function MySurveysPage() {
  const { addToast } = useToast();
  const [surveys, setSurveys] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadSurveys = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = statusFilter ? { status: statusFilter } : {};
      const res = await api.get('/users/me/surveys', { params });
      setSurveys(res.data.surveys || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadSurveys();
  }, [loadSurveys]);

  const handlePublish = async (surveyId) => {
    try {
      await api.post(`/surveys/${surveyId}/publish`);
      addToast('Sondage publié.', 'success');
      loadSurveys();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleClose = async (surveyId) => {
    try {
      await api.post(`/surveys/${surveyId}/close`);
      addToast('Sondage clôturé.', 'info');
      loadSurveys();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async (surveyId) => {
    try {
      await api.delete(`/surveys/${surveyId}`);
      addToast('Sondage supprimé.', 'info');
      loadSurveys();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  return (
    <AppShell>
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white">Mes sondages</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Gérez vos brouillons, publications et sondages clôturés.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filtrer par statut"
            className="rounded-xl border border-border-subtle bg-midnight-deep px-3 py-2 text-sm text-white"
          >
            <option value="">Tous les statuts</option>
            <option value="draft">Brouillons</option>
            <option value="published">Publiés</option>
            <option value="closed">Clôturés</option>
          </select>
          <Link to="/create">
            <Button size="sm">
              <PlusCircle className="w-4 h-4" />
              Créer
            </Button>
          </Link>
        </div>
      </div>

      {loading ? (
        <Loader label="Chargement de vos sondages..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadSurveys} />
      ) : surveys.length === 0 ? (
        <EmptyState
          title="Aucun sondage pour le moment"
          description="Créez votre premier sondage bipolaire pour commencer à collecter des perspectives."
          action={
            <Link to="/create">
              <Button>Créer un sondage</Button>
            </Link>
          }
        />
      ) : (
        <div className="space-y-4">
          {surveys.map((survey) => (
            <Card key={survey.id} className="flex flex-wrap items-center justify-between gap-4">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 mb-1.5">
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-violet-500/20 text-violet-300">
                    {formatSurveyStatusFr(survey.status)}
                  </span>
                  {survey.is_demo && (
                    <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-500/15 text-amber-300 border border-amber-400/30">
                      Démo
                    </span>
                  )}
                  {survey.visibility === 'private' && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs bg-white/10 text-slate-300">
                      <Lock className="w-3 h-3" />
                      Privé
                    </span>
                  )}
                  <span className="text-xs text-ink-muted">
                    {survey.response_count ?? 0} participant(s) · {formatDateFr(survey.created_at)}
                  </span>
                </div>
                <h2 className="text-lg font-semibold text-white truncate">{survey.title}</h2>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {survey.status === 'draft' && (
                  <Button size="sm" onClick={() => handlePublish(survey.id)}>
                    <Send className="w-3.5 h-3.5" />
                    Publier
                  </Button>
                )}
                {survey.status === 'published' && (
                  <>
                    <Link to={`/surveys/${survey.id}/vote`}>
                      <Button variant="secondary" size="sm">
                        <Vote className="w-3.5 h-3.5" />
                        Voter
                      </Button>
                    </Link>
                    <Button variant="secondary" size="sm" onClick={() => handleClose(survey.id)}>
                      Clôturer
                    </Button>
                  </>
                )}
                <Link to={`/surveys/${survey.id}/results`}>
                  <Button variant="secondary" size="sm">
                    <BarChart3 className="w-3.5 h-3.5" />
                    Résultats
                  </Button>
                </Link>
                <Button
                  variant="danger"
                  size="sm"
                  aria-label={`Supprimer ${survey.title}`}
                  onClick={() => handleDelete(survey.id)}
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </AppShell>
  );
}
