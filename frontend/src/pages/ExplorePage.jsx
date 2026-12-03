import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BarChart3, Lock, Search, Users, Vote } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import AppShell from '../components/layout/AppShell';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import EmptyState from '../components/ui/EmptyState';
import ErrorState from '../components/ui/ErrorState';
import Loader from '../components/ui/Loader';
import { formatDateFr, formatSurveyStatusFr } from '../utils/formatters';

const PER_PAGE = 9;

export default function ExplorePage() {
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [status, setStatus] = useState('published');
  const [sort, setSort] = useState('newest');
  const [page, setPage] = useState(1);

  const [surveys, setSurveys] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, pages: 0, total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchSurveys = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = { sort, page, per_page: PER_PAGE, status };
      if (search.trim()) params.search = search.trim();
      if (category.trim()) params.category = category.trim();
      const res = await api.get('/surveys', { params });
      setSurveys(res.data.surveys || []);
      setPagination(res.data.pagination || { page: 1, pages: 0, total: 0 });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [search, category, status, sort, page]);

  useEffect(() => {
    fetchSurveys();
  }, [fetchSurveys]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(1);
    fetchSurveys();
  };

  return (
    <AppShell>
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white">Explorer les sondages</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Découvrez les consultations publiques et exprimez votre perspective.
          </p>
        </div>
        <Link to="/create">
          <Button size="sm">Créer un sondage</Button>
        </Link>
      </div>

      {/* Filter Bar */}
      <Card className="mb-6" padding="p-4">
        <form
          onSubmit={handleSearchSubmit}
          className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center"
        >
          <div className="md:col-span-4 relative">
            <Search className="w-4 h-4 text-ink-subtle absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Rechercher par titre..."
              aria-label="Rechercher par titre"
              className="w-full rounded-xl border border-border-subtle bg-midnight-deep/80 pl-10 pr-3.5 py-2.5 text-sm text-white placeholder:text-ink-subtle focus:outline-none focus:ring-2 focus:ring-violet-glow"
            />
          </div>

          <div className="md:col-span-3">
            <input
              type="text"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setPage(1);
              }}
              placeholder="Catégorie (ex: Tech, RH)"
              aria-label="Filtrer par catégorie"
              className="w-full rounded-xl border border-border-subtle bg-midnight-deep/80 px-3.5 py-2.5 text-sm text-white placeholder:text-ink-subtle focus:outline-none focus:ring-2 focus:ring-violet-glow"
            />
          </div>

          <div className="md:col-span-2">
            <select
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setPage(1);
              }}
              aria-label="Filtrer par statut"
              className="w-full rounded-xl border border-border-subtle bg-midnight-deep/80 px-3 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-violet-glow"
            >
              <option value="published">Publiés</option>
              <option value="closed">Clôturés</option>
            </select>
          </div>

          <div className="md:col-span-3">
            <select
              value={sort}
              onChange={(e) => {
                setSort(e.target.value);
                setPage(1);
              }}
              aria-label="Trier les sondages"
              className="w-full rounded-xl border border-border-subtle bg-midnight-deep/80 px-3 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-violet-glow"
            >
              <option value="newest">Plus récents</option>
              <option value="popular">Plus populaires</option>
            </select>
          </div>
        </form>
      </Card>

      {loading ? (
        <Loader label="Recherche des sondages publics..." />
      ) : error ? (
        <ErrorState message={error} onRetry={fetchSurveys} />
      ) : surveys.length === 0 ? (
        <EmptyState
          title="Aucun sondage trouvé"
          description="Aucun sondage public ne correspond à ces critères pour le moment."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {surveys.map((survey) => (
              <Card key={survey.id} hover className="flex flex-col justify-between gap-4">
                <div>
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-violet-500/20 text-violet-300 border border-violet-400/30">
                      {survey.category || 'Général'}
                    </span>
                    <div className="flex items-center gap-1.5">
                      {survey.is_demo && (
                        <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-500/15 text-amber-300 border border-amber-400/30">
                          Démo
                        </span>
                      )}
                      {survey.is_anonymous && (
                        <span
                          title="Sondage anonyme"
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] bg-blue-500/15 text-blue-300 border border-blue-400/30"
                        >
                          <Lock className="w-3 h-3" />
                          Anonyme
                        </span>
                      )}
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                          survey.status === 'published'
                            ? 'bg-emerald-500/15 text-emerald-300'
                            : 'bg-slate-500/20 text-slate-300'
                        }`}
                      >
                        {formatSurveyStatusFr(survey.status)}
                      </span>
                    </div>
                  </div>

                  <h2 className="text-lg font-semibold text-white line-clamp-2">
                    {survey.title}
                  </h2>
                  {survey.description && (
                    <p className="mt-2 text-sm text-ink-muted line-clamp-2">
                      {survey.description}
                    </p>
                  )}
                </div>

                <div className="pt-3 border-t border-border-subtle space-y-3">
                  <div className="flex items-center justify-between text-xs text-ink-muted">
                    <span className="inline-flex items-center gap-1.5">
                      <Users className="w-3.5 h-3.5 text-violet-soft" />
                      {survey.response_count ?? 0} participant(s)
                    </span>
                    <span>{formatDateFr(survey.created_at)}</span>
                  </div>

                  <div className="flex items-center gap-2">
                    {survey.status === 'published' && (
                      <Link to={`/surveys/${survey.id}/vote`} className="flex-1">
                        <Button size="sm" className="w-full">
                          <Vote className="w-4 h-4" />
                          Participer
                        </Button>
                      </Link>
                    )}
                    <Link
                      to={`/surveys/${survey.id}/results`}
                      className={survey.status === 'published' ? '' : 'flex-1'}
                    >
                      <Button variant="secondary" size="sm" className="w-full">
                        <BarChart3 className="w-4 h-4" />
                        Résultats
                      </Button>
                    </Link>
                  </div>
                </div>
              </Card>
            ))}
          </div>

          {pagination.pages > 1 && (
            <div className="mt-8 flex items-center justify-center gap-3">
              <Button
                variant="secondary"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Précédent
              </Button>
              <span className="text-sm text-ink-muted">
                Page {pagination.page} sur {pagination.pages}
              </span>
              <Button
                variant="secondary"
                size="sm"
                disabled={page >= pagination.pages}
                onClick={() => setPage((p) => p + 1)}
              >
                Suivant
              </Button>
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
