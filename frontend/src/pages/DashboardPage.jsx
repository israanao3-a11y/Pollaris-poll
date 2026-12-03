import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowUpRight,
  Bell,
  FileText,
  PlusCircle,
  TrendingUp,
  Users,
  Vote,
} from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import api, { extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import AppShell from '../components/layout/AppShell';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import EmptyState from '../components/ui/EmptyState';
import ErrorState from '../components/ui/ErrorState';
import KpiCard from '../components/ui/KpiCard';
import Loader from '../components/ui/Loader';
import {
  formatActivityLabelFr,
  formatConsensusClassificationFr,
  formatRelativeTimeFr,
  getUserInitials,
} from '../utils/formatters';

export default function DashboardPage() {
  const { user } = useAuth();
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [bellOpen, setBellOpen] = useState(false);
  const [showAllActivity, setShowAllActivity] = useState(false);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/stats/overview');
      setOverview(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const activities = overview?.recent_activity || [];
  const visibleActivities = showAllActivity ? activities : activities.slice(0, 5);
  const weekPct = overview?.votes_change_week_pct;

  return (
    <AppShell>
      {/* Top Greeting Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 mb-8">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white">
            Bonjour {user?.username} !
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Voici un aperçu de votre activité sur POLARIS
          </p>
        </div>

        <div className="flex items-center gap-3 relative">
          <Link to="/create">
            <Button size="sm">
              <PlusCircle className="w-4 h-4" />
              Nouveau sondage
            </Button>
          </Link>

          <button
            type="button"
            onClick={() => setBellOpen((o) => !o)}
            aria-label="Notifications d'activité récente"
            className="relative p-2.5 rounded-xl bg-white/5 border border-border-subtle text-slate-200 hover:bg-white/10 focus:outline-none focus:ring-2 focus:ring-violet-glow"
          >
            <Bell className="w-5 h-5" />
            {activities.length > 0 && (
              <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-violet-glow" />
            )}
          </button>

          <Link
            to="/profile"
            aria-label="Profil utilisateur"
            className="w-10 h-10 rounded-full bg-gradient-to-br from-violet-500 to-blue-500 flex items-center justify-center text-xs font-bold text-white border border-white/20"
          >
            {getUserInitials(user?.username)}
          </Link>

          {bellOpen && (
            <div className="absolute right-0 top-12 z-40 w-80 glass-card rounded-2xl p-4 border border-border-bright shadow-2xl">
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm font-semibold text-white">Activité récente</span>
                <button
                  type="button"
                  onClick={() => setBellOpen(false)}
                  className="text-xs text-ink-muted hover:text-white"
                >
                  Fermer
                </button>
              </div>
              {activities.length === 0 ? (
                <p className="text-xs text-ink-muted py-3">Aucune activité enregistrée.</p>
              ) : (
                <ul className="space-y-2.5 max-h-64 overflow-y-auto">
                  {activities.slice(0, 6).map((ev) => (
                    <li key={ev.id} className="text-xs border-b border-border-subtle pb-2 last:border-0">
                      <Link
                        to={`/surveys/${ev.survey_id}/results`}
                        onClick={() => setBellOpen(false)}
                        className="text-slate-200 hover:text-violet-soft block"
                      >
                        {formatActivityLabelFr(ev)}
                      </Link>
                      <span className="text-ink-subtle">{formatRelativeTimeFr(ev.seconds_ago)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>

      {loading ? (
        <Loader label="Chargement de votre tableau de bord..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadOverview} />
      ) : (
        <div className="space-y-6">
          {/* Four Gradient KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
            <KpiCard
              label="Sondages créés"
              value={overview.total_surveys}
              icon={FileText}
              gradient="violet"
              subtitle={`${overview.active_surveys} actif(s)`}
            />
            <KpiCard
              label="Participants"
              value={overview.total_participants}
              icon={Users}
              gradient="blue"
            />
            <KpiCard
              label="Votes"
              value={overview.total_votes}
              icon={Vote}
              gradient="green"
            />
            <KpiCard
              label="Taux d'engagement"
              value={`${overview.engagement_rate ?? 0} %`}
              icon={TrendingUp}
              gradient="orange"
            />
          </div>

          {/* Main Grid: Recent Activity + Weekly Line Chart */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Activité récente */}
            <Card className="lg:col-span-5 flex flex-col">
              <div className="flex items-center justify-between gap-2 mb-4">
                <div className="flex items-center gap-2">
                  <Activity className="w-5 h-5 text-violet-soft" />
                  <h2 className="text-lg font-semibold text-white">Activité récente</h2>
                </div>
                {activities.length > 5 && (
                  <button
                    type="button"
                    onClick={() => setShowAllActivity((prev) => !prev)}
                    className="text-xs font-medium text-violet-soft hover:text-white"
                  >
                    {showAllActivity ? 'Réduire' : 'Voir tout'}
                  </button>
                )}
              </div>

              {visibleActivities.length === 0 ? (
                <EmptyState
                  title="Aucune activité récente"
                  description="Publiez un sondage ou recevez votre première réponse pour voir le fil d'activité."
                />
              ) : (
                <ul className="space-y-3 flex-1">
                  {visibleActivities.map((ev) => (
                    <li
                      key={ev.id}
                      className="flex items-start justify-between gap-3 rounded-xl bg-white/5 border border-border-subtle px-3.5 py-3"
                    >
                      <div className="min-w-0">
                        <Link
                          to={`/surveys/${ev.survey_id}/results`}
                          className="text-sm font-medium text-slate-100 hover:text-violet-soft line-clamp-2"
                        >
                          {formatActivityLabelFr(ev)}
                        </Link>
                        <p className="text-xs text-ink-subtle mt-0.5">
                          {formatRelativeTimeFr(ev.seconds_ago)}
                        </p>
                      </div>
                      <Link
                        to={`/surveys/${ev.survey_id}/results`}
                        aria-label="Voir le sondage"
                        className="text-ink-muted hover:text-white shrink-0"
                      >
                        <ArrowUpRight className="w-4 h-4" />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            {/* Statistiques globales */}
            <Card className="lg:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
                <div>
                  <h2 className="text-lg font-semibold text-white">Statistiques globales</h2>
                  <p className="text-xs text-ink-muted mt-0.5">
                    Votes enregistrés sur les 7 derniers jours (Lun – Dim)
                  </p>
                </div>

                {weekPct !== null && weekPct !== undefined && (
                  <span
                    className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold border ${
                      weekPct >= 0
                        ? 'bg-emerald-500/15 text-emerald-300 border-emerald-400/30'
                        : 'bg-rose-500/15 text-rose-300 border-rose-400/30'
                    }`}
                  >
                    {weekPct >= 0 ? `+${weekPct}%` : `${weekPct}%`} vs semaine préc.
                  </span>
                )}
              </div>

              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={overview.votes_per_weekday || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis dataKey="label" stroke="#94a3b8" fontSize={12} />
                    <YAxis allowDecimals={false} stroke="#94a3b8" fontSize={12} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#111833',
                        borderColor: 'rgba(139,92,246,0.4)',
                        borderRadius: '12px',
                        color: '#f8fafc',
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="votes"
                      name="Votes"
                      stroke="#8b5cf6"
                      strokeWidth={3}
                      dot={{ r: 4, fill: '#38bdf8', strokeWidth: 2, stroke: '#8b5cf6' }}
                      activeDot={{ r: 6 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          {/* Latest Survey Results */}
          {overview.latest_results?.length > 0 && (
            <Card>
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-semibold text-white">Derniers résultats</h2>
                <Link
                  to="/analytics"
                  className="text-xs font-medium text-violet-soft hover:text-white"
                >
                  Toutes les analytiques
                </Link>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {overview.latest_results.map((item) => (
                  <Link
                    key={item.survey_id}
                    to={`/surveys/${item.survey_id}/results`}
                    className="rounded-xl bg-white/5 border border-border-subtle p-4 hover:border-violet-glow/50 transition-colors"
                  >
                    <p className="text-sm font-semibold text-white truncate">{item.title}</p>
                    <div className="mt-2 flex items-center justify-between text-xs text-ink-muted">
                      <span>{item.response_count} participant(s)</span>
                      <span>
                        {item.overall_consensus_score !== null
                          ? `${item.overall_consensus_score}/100 · ${formatConsensusClassificationFr(
                              item.overall_classification
                            )}`
                          : 'Sans question bipolaire'}
                      </span>
                    </div>
                  </Link>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}
    </AppShell>
  );
}
