import { useCallback, useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, MessageSquare, Swords, Trophy } from 'lucide-react';
import api, { extractErrorCode, extractErrorMessage } from '../api/client';
import AppShell from '../components/layout/AppShell';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import ErrorState from '../components/ui/ErrorState';
import Loader from '../components/ui/Loader';
import { formatDateFr } from '../utils/formatters';

export default function BattlePage() {
  const { id } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const questionIdParam = searchParams.get('question_id');

  const [bipolarQuestions, setBipolarQuestions] = useState([]);
  const [activeQid, setActiveQid] = useState(questionIdParam ? Number(questionIdParam) : null);
  const [battle, setBattle] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadBattle = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      let targetQid = activeQid;
      if (!targetQid) {
        const resResults = await api.get(`/surveys/${id}/results`);
        const bips = (resResults.data.questions || []).filter(
          (q) => q.question_type === 'bipolar'
        );
        setBipolarQuestions(bips);
        if (bips.length === 0) {
          setError('Ce sondage ne contient aucune question bipolaire.');
          setLoading(false);
          return;
        }
        targetQid = bips[0].question_id;
        setActiveQid(targetQid);
      } else if (bipolarQuestions.length === 0) {
        const resResults = await api.get(`/surveys/${id}/results`);
        setBipolarQuestions(
          (resResults.data.questions || []).filter((q) => q.question_type === 'bipolar')
        );
      }

      const resBattle = await api.get(`/surveys/${id}/battle`, {
        params: { question_id: targetQid, page, per_page: 10 },
      });
      setBattle(resBattle.data);
    } catch (err) {
      if (extractErrorCode(err) === 'BLIND_RESULTS_HIDDEN') {
        setError('Les résultats de ce sondage aveugle sont masqués jusqu’à sa clôture.');
      } else {
        setError(extractErrorMessage(err));
      }
    } finally {
      setLoading(false);
    }
  }, [id, activeQid, page, bipolarQuestions.length]);

  useEffect(() => {
    loadBattle();
  }, [loadBattle]);

  return (
    <AppShell>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link to={`/surveys/${id}/results`}>
            <Button variant="secondary" size="sm">
              <ArrowLeft className="w-4 h-4" />
              Résultats
            </Button>
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-white flex items-center gap-2">
              <Swords className="w-6 h-6 text-violet-soft" />
              Bataille d&apos;opinions
            </h1>
          </div>
        </div>

        {bipolarQuestions.length > 1 && (
          <select
            value={activeQid || ''}
            onChange={(e) => {
              const next = Number(e.target.value);
              setActiveQid(next);
              setPage(1);
              setSearchParams({ question_id: String(next) });
            }}
            aria-label="Choisir une question bipolaire"
            className="rounded-xl border border-border-subtle bg-midnight-deep px-3 py-2 text-sm text-white"
          >
            {bipolarQuestions.map((q) => (
              <option key={q.question_id} value={q.question_id}>
                {q.text}
              </option>
            ))}
          </select>
        )}
      </div>

      {loading ? (
        <Loader label="Chargement de la bataille d'opinions..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadBattle} />
      ) : (
        battle && (
          <div className="space-y-6">
            <Card>
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h2 className="text-lg font-semibold text-white">{battle.question_text}</h2>
                  <p className="text-xs text-ink-muted mt-1">
                    {battle.total_voters} votant(s) · Point médian : {battle.midpoint} ({battle.center_voters} au centre)
                  </p>
                </div>

                {battle.strongest_represented_side && (
                  <div className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-violet-500/20 border border-violet-400/40 text-xs font-semibold text-violet-200">
                    <Trophy className="w-4 h-4 text-amber-300" />
                    {battle.is_tie
                      ? 'Égalité parfaite entre les deux camps'
                      : `Camp le plus représenté : ${
                          battle.strongest_represented_side === 'side_a'
                            ? battle.side_a.label
                            : battle.side_b.label
                        }${battle.is_close_call ? ' (écart serré)' : ''}`}
                  </div>
                )}
              </div>
            </Card>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {[
                { key: 'side_a', data: battle.side_a, accent: 'border-blue-500/40', badge: 'bg-blue-500/20 text-blue-200' },
                { key: 'side_b', data: battle.side_b, accent: 'border-violet-500/40', badge: 'bg-violet-500/20 text-violet-200' },
              ].map(({ key, data, accent, badge }) => (
                <Card key={key} className={`space-y-5 ${accent}`}>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <span className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold mb-2 ${badge}`}>
                        {key === 'side_a' ? 'Camp A (Gauche)' : 'Camp B (Droite)'}
                      </span>
                      <h3 className="text-xl font-bold text-white">{data.label}</h3>
                    </div>
                    <div className="text-right">
                      <p className="text-2xl font-extrabold text-white">{data.share}%</p>
                      <p className="text-xs text-ink-muted">{data.voter_count} votant(s)</p>
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-3 text-center rounded-xl bg-white/5 border border-border-subtle p-3 text-xs">
                    <div>
                      <p className="text-ink-muted">Position moy.</p>
                      <p className="font-bold text-white mt-0.5">{data.mean_position ?? '—'}</p>
                    </div>
                    <div>
                      <p className="text-ink-muted">Écart-type</p>
                      <p className="font-bold text-white mt-0.5">{data.std_dev ?? '—'}</p>
                    </div>
                    <div>
                      <p className="text-ink-muted">Arguments</p>
                      <p className="font-bold text-white mt-0.5">{data.argument_count}</p>
                    </div>
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-3">
                      Arguments des participants
                    </h4>
                    {data.arguments.length === 0 ? (
                      <p className="text-sm text-ink-subtle italic">
                        Aucun argument saisi pour ce camp.
                      </p>
                    ) : (
                      <ul className="space-y-2.5">
                        {data.arguments.map((arg, idx) => (
                          <li
                            key={idx}
                            className="rounded-xl bg-white/5 border border-border-subtle p-3.5 text-sm text-slate-200"
                          >
                            <div className="flex items-start gap-2">
                              <MessageSquare className="w-4 h-4 text-violet-soft shrink-0 mt-0.5" />
                              <p className="flex-1">{arg.explanation}</p>
                            </div>
                            <div className="mt-2 flex items-center justify-between text-[11px] text-ink-subtle">
                              <span>Position : {arg.numeric_value}</span>
                              <span>{formatDateFr(arg.submitted_at)}</span>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </Card>
              ))}
            </div>

            {(battle.side_a.pagination.pages > 1 || battle.side_b.pagination.pages > 1) && (
              <div className="flex justify-center gap-3">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Page précédente
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={
                    page >= Math.max(battle.side_a.pagination.pages, battle.side_b.pagination.pages)
                  }
                  onClick={() => setPage((p) => p + 1)}
                >
                  Page suivante
                </Button>
              </div>
            )}
          </div>
        )
      )}
    </AppShell>
  );
}
