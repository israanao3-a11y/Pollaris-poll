import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { LogOut, Mail } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import AppShell from '../components/layout/AppShell';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import ErrorState from '../components/ui/ErrorState';
import Loader from '../components/ui/Loader';
import {
  formatDateFr,
  formatSurveyStatusFr,
  getUserInitials,
} from '../utils/formatters';

export default function ProfilePage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [surveys, setSurveys] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadMySurveys = useCallback(async () => {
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
    loadMySurveys();
  }, [loadMySurveys]);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <AppShell>
      <div className="mb-8">
        <h1 className="text-2xl sm:text-3xl font-bold text-white">Profil</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Informations de votre compte et historique de vos sondages.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-4 space-y-5">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-full bg-gradient-to-br from-violet-500 to-blue-500 flex items-center justify-center text-xl font-bold text-white shrink-0">
              {getUserInitials(user?.username)}
            </div>
            <div className="min-w-0">
              <h2 className="text-xl font-bold text-white truncate">{user?.username}</h2>
              <p className="text-sm text-ink-muted flex items-center gap-1.5 mt-1 truncate">
                <Mail className="w-3.5 h-3.5 shrink-0" />
                {user?.email}
              </p>
            </div>
          </div>

          <div className="pt-4 border-t border-border-subtle text-xs text-ink-muted">
            Compte créé le {formatDateFr(user?.created_at)}
          </div>

          <Button variant="danger" className="w-full" onClick={handleLogout}>
            <LogOut className="w-4 h-4" />
            Se déconnecter
          </Button>
        </Card>

        <Card className="lg:col-span-8">
          <h2 className="text-lg font-semibold text-white mb-4">
            Vos sondages ({surveys.length})
          </h2>
          {loading ? (
            <Loader label="Chargement de vos sondages..." />
          ) : error ? (
            <ErrorState message={error} onRetry={loadMySurveys} />
          ) : surveys.length === 0 ? (
            <p className="text-sm text-ink-muted">Vous n&apos;avez créé aucun sondage.</p>
          ) : (
            <ul className="space-y-2.5">
              {surveys.map((s) => (
                <li
                  key={s.id}
                  className="flex items-center justify-between gap-3 rounded-xl bg-white/5 border border-border-subtle px-4 py-3"
                >
                  <div className="min-w-0">
                    <Link
                      to={`/surveys/${s.id}/results`}
                      className="text-sm font-semibold text-white hover:text-violet-soft truncate block"
                    >
                      {s.title}
                    </Link>
                    <span className="text-xs text-ink-muted">
                      {formatSurveyStatusFr(s.status)} · {s.response_count ?? 0} participant(s)
                    </span>
                  </div>
                  <Link to={`/surveys/${s.id}/results`}>
                    <Button variant="secondary" size="sm">
                      Ouvrir
                    </Button>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
