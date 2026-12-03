import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Download,
  EyeOff,
  FileBadge2,
  GitBranch,
  MessageSquare,
  Plus,
  Swords,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import api, { extractErrorCode, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import AppShell from '../components/layout/AppShell';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import EmptyState from '../components/ui/EmptyState';
import ErrorState from '../components/ui/ErrorState';
import Input from '../components/ui/Input';
import Loader from '../components/ui/Loader';
import Modal from '../components/ui/Modal';
import {
  formatConsensusClassificationFr,
  formatDateFr,
  formatSurveyStatusFr,
} from '../utils/formatters';

const TABS = [
  { id: 'overview', label: 'Aperçu' },
  { id: 'stats', label: 'Statistiques' },
  { id: 'consensus', label: 'Consensus' },
  { id: 'evolution', label: 'Évolution' },
];

export default function ResultsPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { addToast } = useToast();

  const [activeTab, setActiveTab] = useState('overview');
  const [results, setResults] = useState(null);
  const [consensus, setConsensus] = useState(null);
  const [evolution, setEvolution] = useState(null);
  const [selectedBipolarId, setSelectedBipolarId] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [blindBlocked, setBlindBlocked] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  // Wave modal state (for creator)
  const [waveModalOpen, setWaveModalOpen] = useState(false);
  const [waveLabel, setWaveLabel] = useState('');
  const [waveStart, setWaveStart] = useState('');
  const [waveEnd, setWaveEnd] = useState('');
  const [creatingWave, setCreatingWave] = useState(false);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError('');
    setBlindBlocked(false);
    try {
      const [resData, consData, evoData] = await Promise.all([
        api.get(`/surveys/${id}/results`),
        api.get(`/surveys/${id}/consensus`),
        api.get(`/surveys/${id}/evolution`),
      ]);
      setResults(resData.data);
      setConsensus(consData.data);
      setEvolution(evoData.data);

      const firstBipolar = (resData.data.questions || []).find(
        (q) => q.question_type === 'bipolar'
      );
      if (firstBipolar) {
        setSelectedBipolarId(firstBipolar.question_id);
      }
    } catch (err) {
      if (extractErrorCode(err) === 'BLIND_RESULTS_HIDDEN') {
        setBlindBlocked(true);
      } else {
        setError(extractErrorMessage(err));
      }
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const handleDownloadPdf = async () => {
    setDownloadingPdf(true);
    try {
      const res = await api.get(`/surveys/${id}/decision-passport?format=pdf`, {
        responseType: 'blob',
      });
      const blob = new Blob([res.data], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `polaris-rapport-${id}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      addToast('Rapport PDF téléchargé.', 'success');
    } catch (err) {
      addToast(extractErrorMessage(err, 'Erreur lors du téléchargement du PDF.'), 'error');
    } finally {
      setDownloadingPdf(false);
    }
  };

  const handleCreateWave = async (e) => {
    e.preventDefault();
    if (!waveLabel.trim()) return;
    setCreatingWave(true);
    try {
      await api.post(`/surveys/${id}/waves`, {
        wave_label: waveLabel.trim(),
        start_date: waveStart ? new Date(waveStart).toISOString() : null,
        end_date: waveEnd ? new Date(waveEnd).toISOString() : null,
      });
      addToast('Nouvelle vague créée en brouillon.', 'success');
      setWaveModalOpen(false);
      setWaveLabel('');
      setWaveStart('');
      setWaveEnd('');
      loadAnalytics();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setCreatingWave(false);
    }
  };

  const survey = results?.survey;
  const isCreator = user && survey && user.id === survey.creator_id;
  const bipolarQuestions = (results?.questions || []).filter(
    (q) => q.question_type === 'bipolar'
  );
  const activeBipolar =
    bipolarQuestions.find((q) => q.question_id === selectedBipolarId) ||
    bipolarQuestions[0] ||
    null;
  const activeConsensus =
    (consensus?.questions || []).find(
      (q) => q.question_id === activeBipolar?.question_id
    ) || null;

  const donutScore = activeConsensus?.score ?? consensus?.overall_score ?? 0;
  const donutClass =
    activeConsensus?.classification ?? consensus?.overall_classification ?? 'no_data';
  const donutData = [
    { name: 'Consensus', value: donutScore },
    { name: 'Dispersion', value: Math.max(0, 100 - donutScore) },
  ];

  return (
    <AppShell>
      {/* Header */}
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white">Résultats du sondage</h1>
          {survey && (
            <p className="mt-1 text-sm text-ink-muted flex flex-wrap items-center gap-2">
              <span>
                {survey.title} · {results.total_responses} participant(s) ·{' '}
                {formatSurveyStatusFr(survey.status)}
              </span>
              {survey.is_demo && (
                <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-500/15 text-amber-300 border border-amber-400/30">
                  Démo
                </span>
              )}
            </p>
          )}
        </div>

        {!blindBlocked && !error && results && (
          <div className="flex flex-wrap items-center gap-2.5">
            {activeBipolar && (
              <Link to={`/surveys/${id}/battle?question_id=${activeBipolar.question_id}`}>
                <Button variant="secondary" size="sm">
                  <Swords className="w-4 h-4" />
                  Bataille d&apos;opinions
                </Button>
              </Link>
            )}
            <Link to={`/surveys/${id}/decision-passport`}>
              <Button variant="secondary" size="sm">
                <FileBadge2 className="w-4 h-4" />
                Passeport de décision
              </Button>
            </Link>
            <Button size="sm" onClick={handleDownloadPdf} loading={downloadingPdf}>
              <Download className="w-4 h-4" />
              Télécharger le rapport PDF
            </Button>
          </div>
        )}
      </div>

      {loading ? (
        <Loader label="Calcul des analytiques en cours..." />
      ) : blindBlocked ? (
        <Card className="text-center py-12 space-y-4 border-violet-glow/40">
          <div className="w-14 h-14 rounded-2xl bg-violet-500/20 border border-violet-400/30 flex items-center justify-center text-violet-300 mx-auto">
            <EyeOff className="w-7 h-7" />
          </div>
          <h2 className="text-xl font-bold text-white">Résultats masqués (Sondage aveugle)</h2>
          <p className="text-sm text-ink-muted max-w-lg mx-auto">
            Ce sondage est configuré en mode aveugle. Pour éviter tout biais pendant la collecte, les résultats resteront confidentiels jusqu&apos;à la clôture du sondage par son créateur.
          </p>
          <div className="pt-2">
            <Link to={`/surveys/${id}/vote`}>
              <Button>Participer au sondage</Button>
            </Link>
          </div>
        </Card>
      ) : error ? (
        <ErrorState message={error} onRetry={loadAnalytics} />
      ) : (
        <div className="space-y-6">
          {/* Tabs */}
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border-subtle pb-3">
            <div className="flex flex-wrap gap-2">
              {TABS.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`px-4 py-2 rounded-xl text-sm font-semibold transition-all cursor-pointer ${
                    activeTab === tab.id
                      ? 'bg-violet-primary text-white shadow-md'
                      : 'text-ink-muted hover:text-white hover:bg-white/5'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {bipolarQuestions.length > 1 && (
              <select
                value={activeBipolar?.question_id || ''}
                onChange={(e) => setSelectedBipolarId(Number(e.target.value))}
                aria-label="Sélectionner la question bipolaire"
                className="rounded-xl border border-border-subtle bg-midnight-deep px-3 py-2 text-xs text-white"
              >
                {bipolarQuestions.map((q) => (
                  <option key={q.question_id} value={q.question_id}>
                    {q.text}
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* TAB 1: APERÇU (3 mockup cards) */}
          {activeTab === 'overview' && (
            <>
              {!activeBipolar ? (
                <EmptyState
                  title="Aucune question bipolaire dans ce sondage"
                  description="Consultez l'onglet Statistiques pour visualiser les résultats des autres types de questions."
                />
              ) : (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                  {/* Card 1: Distribution des réponses */}
                  <Card className="lg:col-span-5">
                    <h2 className="text-base font-semibold text-white mb-1">
                      Distribution des réponses
                    </h2>
                    <p className="text-xs text-ink-muted mb-4">
                      {activeBipolar.left_label} ↔ {activeBipolar.right_label}
                    </p>
                    <div className="h-64 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart
                          data={activeBipolar.stats.histogram.map((b) => ({
                            ...b,
                            label: `${Math.round(b.bin_start)}`,
                          }))}
                        >
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                          <XAxis dataKey="label" stroke="#94a3b8" fontSize={11} />
                          <YAxis
                            stroke="#94a3b8"
                            fontSize={11}
                            domain={[0, 100]}
                            unit="%"
                          />
                          <Tooltip
                            formatter={(val) => [`${val}%`, 'Part']}
                            contentStyle={{
                              backgroundColor: '#111833',
                              borderColor: 'rgba(139,92,246,0.4)',
                              borderRadius: '12px',
                              color: '#f8fafc',
                            }}
                          />
                          <Bar dataKey="percentage" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </Card>

                  {/* Card 2: Indicateur de consensus (Donut) */}
                  <Card className="lg:col-span-4 flex flex-col items-center justify-center text-center">
                    <h2 className="text-base font-semibold text-white mb-2">
                      Indicateur de consensus
                    </h2>
                    <div className="relative w-52 h-52">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie
                            data={donutData}
                            innerRadius={62}
                            outerRadius={82}
                            startAngle={90}
                            endAngle={-270}
                            dataKey="value"
                            stroke="none"
                          >
                            <Cell fill="#8b5cf6" />
                            <Cell fill="rgba(148,163,184,0.16)" />
                          </Pie>
                        </PieChart>
                      </ResponsiveContainer>
                      <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                        <span className="text-3xl font-extrabold text-white">
                          {activeConsensus?.score !== null && activeConsensus?.score !== undefined
                            ? `${Math.round(activeConsensus.score)}%`
                            : '—'}
                        </span>
                        <span className="text-[11px] text-ink-muted">Score</span>
                      </div>
                    </div>
                    <p className="text-sm font-semibold text-violet-soft mt-1">
                      {formatConsensusClassificationFr(donutClass)}
                    </p>
                  </Card>

                  {/* Card 3: Statistiques clés */}
                  <Card className="lg:col-span-3">
                    <h2 className="text-base font-semibold text-white mb-4">
                      Statistiques clés
                    </h2>
                    <dl className="divide-y divide-border-subtle text-sm">
                      {[
                        ['Moyenne', activeBipolar.stats.mean],
                        ['Médiane', activeBipolar.stats.median],
                        ['Écart-type', activeBipolar.stats.std_dev],
                        ['Min', activeBipolar.stats.min],
                        ['Max', activeBipolar.stats.max],
                      ].map(([label, val]) => (
                        <div key={label} className="py-3 flex items-center justify-between">
                          <dt className="text-ink-muted">{label}</dt>
                          <dd className="font-semibold text-white">
                            {val !== null && val !== undefined ? val : '—'}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </Card>
                </div>
              )}
            </>
          )}

          {/* TAB 2: STATISTIQUES (all question types + participation over time) */}
          {activeTab === 'stats' && (
            <div className="space-y-6">
              {(results.questions || []).map((q, idx) => (
                <Card key={q.question_id} className="space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-base font-semibold text-white">
                      {idx + 1}. {q.text}
                    </h3>
                    <span className="text-xs px-2.5 py-0.5 rounded-full bg-white/10 text-ink-muted">
                      {q.question_type}
                    </span>
                  </div>

                  {q.question_type === 'bipolar' && (
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-center">
                      <div className="rounded-xl bg-blue-500/15 border border-blue-400/30 p-3">
                        <p className="text-xs text-blue-200">{q.left_label}</p>
                        <p className="text-xl font-bold text-white mt-1">
                          {q.stats.distribution.left_percentage}%
                        </p>
                        <p className="text-xs text-ink-muted">
                          {q.stats.distribution.left_count} vote(s)
                        </p>
                      </div>
                      <div className="rounded-xl bg-white/5 border border-border-subtle p-3">
                        <p className="text-xs text-slate-300">Centre ({q.stats.midpoint})</p>
                        <p className="text-xl font-bold text-white mt-1">
                          {q.stats.distribution.center_percentage}%
                        </p>
                        <p className="text-xs text-ink-muted">
                          {q.stats.distribution.center_count} vote(s)
                        </p>
                      </div>
                      <div className="rounded-xl bg-violet-500/15 border border-violet-400/30 p-3">
                        <p className="text-xs text-violet-200">{q.right_label}</p>
                        <p className="text-xl font-bold text-white mt-1">
                          {q.stats.distribution.right_percentage}%
                        </p>
                        <p className="text-xs text-ink-muted">
                          {q.stats.distribution.right_count} vote(s)
                        </p>
                      </div>
                    </div>
                  )}

                  {(q.question_type === 'multiple_choice' || q.question_type === 'yes_no') && (
                    <div className="space-y-2.5">
                      {q.stats.options.map((opt) => (
                        <div key={opt.option_id} className="space-y-1">
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-200 font-medium">{opt.text}</span>
                            <span className="text-ink-muted">
                              {opt.count} ({opt.percentage}%)
                            </span>
                          </div>
                          <div className="h-2.5 rounded-full bg-white/10 overflow-hidden">
                            <div
                              className="h-full rounded-full bg-gradient-to-r from-blue-500 to-violet-500"
                              style={{ width: `${opt.percentage}%` }}
                            />
                          </div>
                        </div>
                      ))}
                      {q.stats.most_selected.length > 0 && (
                        <p className="text-xs text-violet-soft pt-1">
                          {q.stats.is_tie ? 'Égalité en tête : ' : 'Option majoritaire : '}
                          {q.stats.most_selected.map((o) => o.text).join(', ')}
                        </p>
                      )}
                    </div>
                  )}

                  {q.question_type === 'ranking' && (
                    <div className="space-y-2">
                      {q.stats.priority_order.map((opt, rIdx) => (
                        <div
                          key={opt.option_id}
                          className="flex items-center justify-between rounded-xl bg-white/5 border border-border-subtle px-4 py-2.5 text-sm"
                        >
                          <span className="text-white">
                            <strong className="text-violet-soft mr-2">#{rIdx + 1}</strong>
                            {opt.text}
                          </span>
                          <span className="text-xs text-ink-muted">
                            Rang moyen : {opt.average_rank ?? '—'}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}

                  {q.question_type === 'open_ended' && (
                    <div className="space-y-4">
                      {q.stats.keyword_frequency.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold text-ink-muted mb-2">
                            Mots-clés fréquents
                          </p>
                          <div className="flex flex-wrap gap-2">
                            {q.stats.keyword_frequency.map((kw) => (
                              <span
                                key={kw.keyword}
                                className="px-2.5 py-1 rounded-full text-xs bg-violet-500/20 text-violet-200 border border-violet-400/30"
                              >
                                {kw.keyword} ({kw.count})
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      {q.stats.answers.length === 0 ? (
                        <p className="text-xs text-ink-muted">Aucune réponse textuelle.</p>
                      ) : (
                        <ul className="space-y-2 max-h-60 overflow-y-auto">
                          {q.stats.answers.map((ans, aIdx) => (
                            <li
                              key={aIdx}
                              className="flex items-start gap-2.5 rounded-xl bg-white/5 border border-border-subtle p-3 text-sm text-slate-200"
                            >
                              <MessageSquare className="w-4 h-4 text-violet-soft shrink-0 mt-0.5" />
                              <span>{ans.text}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </Card>
              ))}

              {/* Participation Over Time */}
              <Card>
                <h3 className="text-base font-semibold text-white mb-4">
                  Participation dans le temps
                </h3>
                {results.participation_over_time.length === 0 ? (
                  <p className="text-sm text-ink-muted">Aucune participation enregistrée.</p>
                ) : (
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={results.participation_over_time}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                        <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} />
                        <YAxis allowDecimals={false} stroke="#94a3b8" fontSize={11} />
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
                          dataKey="count"
                          name="Réponses"
                          stroke="#38bdf8"
                          strokeWidth={2.5}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>
            </div>
          )}

          {/* TAB 3: CONSENSUS & POLARIZATION */}
          {activeTab === 'consensus' && (
            <div className="space-y-6">
              {(consensus?.questions || []).length === 0 ? (
                <EmptyState
                  title="Aucune question bipolaire"
                  description="Les scores de consensus sont calculés pour les questions bipolaires."
                />
              ) : (
                consensus.questions.map((cq) => (
                  <Card key={cq.question_id} className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-lg font-semibold text-white">{cq.text}</h3>
                      <span className="px-3 py-1 rounded-full text-xs font-bold bg-violet-500/20 text-violet-200 border border-violet-400/30">
                        {cq.score !== null ? `${cq.score} / 100` : 'N/A'} ·{' '}
                        {formatConsensusClassificationFr(cq.classification)}
                      </span>
                    </div>

                    <p className="text-sm text-slate-200">{cq.interpretation}</p>

                    <div className="rounded-xl bg-white/5 border border-border-subtle p-4 space-y-1.5 text-xs">
                      <p className="font-semibold text-white">
                        Indicateur de polarisation ({cq.polarization.status})
                      </p>
                      <p className="text-ink-muted">{cq.polarization.note}</p>
                      {cq.polarization.bimodality_coefficient !== null && (
                        <p className="text-ink-subtle">
                          Coefficient de bimodalité : {cq.polarization.bimodality_coefficient} (seuil :{' '}
                          {cq.polarization.bimodality_threshold})
                        </p>
                      )}
                    </div>
                  </Card>
                ))
              )}
            </div>
          )}

          {/* TAB 4: ÉVOLUTION */}
          {activeTab === 'evolution' && (
            <div className="space-y-6">
              <div className="flex items-center justify-between gap-4">
                <div>
                  <h2 className="text-lg font-semibold text-white">Évolution des opinions</h2>
                  <p className="text-xs text-ink-muted">
                    Comparaison chronologique des vagues liées à ce sondage
                  </p>
                </div>
                {isCreator && (
                  <Button size="sm" onClick={() => setWaveModalOpen(true)}>
                    <Plus className="w-4 h-4" />
                    Nouvelle vague
                  </Button>
                )}
              </div>

              {evolution?.status === 'only_one_wave' ? (
                <EmptyState
                  icon={GitBranch}
                  title="Une seule vague disponible"
                  description={evolution.message}
                />
              ) : (
                <>
                  <Card>
                    <h3 className="text-base font-semibold text-white mb-4">
                      Participation par vague
                    </h3>
                    <div className="space-y-2">
                      {(evolution?.participation_evolution || []).map((w) => (
                        <div
                          key={w.wave_id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white/5 border border-border-subtle px-4 py-3 text-sm"
                        >
                          <div>
                            <span className="font-semibold text-white">{w.wave_label}</span>
                            <span className="text-xs text-ink-muted ml-2">
                              ({formatDateFr(w.start_date)})
                            </span>
                          </div>
                          <div className="text-xs text-slate-200">
                            {w.response_count} participant(s)
                            {w.delta_from_previous !== null && (
                              <span className="ml-2 text-violet-soft">
                                ({w.delta_from_previous >= 0 ? `+${w.delta_from_previous}` : w.delta_from_previous})
                              </span>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </Card>

                  {(evolution?.questions || []).map((eq) => (
                    <Card key={eq.position} className="space-y-4">
                      <h3 className="text-base font-semibold text-white">{eq.text}</h3>
                      <div className="overflow-x-auto">
                        <table className="w-full text-sm text-left">
                          <thead>
                            <tr className="text-xs text-ink-muted border-b border-border-subtle">
                              <th className="py-2 pr-4">Vague</th>
                              <th className="py-2 pr-4">n</th>
                              <th className="py-2 pr-4">Moyenne</th>
                              <th className="py-2 pr-4">Médiane</th>
                              <th className="py-2 pr-4">Écart-type</th>
                              <th className="py-2">Consensus</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border-subtle">
                            {eq.waves.map((w) => (
                              <tr key={w.wave_id}>
                                <td className="py-2.5 pr-4 font-medium text-white">
                                  {w.wave_label}
                                </td>
                                <td className="py-2.5 pr-4 text-slate-300">{w.n}</td>
                                <td className="py-2.5 pr-4 text-slate-300">{w.mean ?? '—'}</td>
                                <td className="py-2.5 pr-4 text-slate-300">{w.median ?? '—'}</td>
                                <td className="py-2.5 pr-4 text-slate-300">{w.std_dev ?? '—'}</td>
                                <td className="py-2.5 text-violet-soft">
                                  {w.consensus_score ?? '—'}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </Card>
                  ))}

                  {evolution?.excluded?.length > 0 && (
                    <Card className="border-amber-500/30">
                      <h3 className="text-sm font-semibold text-amber-300 mb-2">
                        Questions exclues de la comparaison
                      </h3>
                      <ul className="space-y-1.5 text-xs text-ink-muted">
                        {evolution.excluded.map((ex, i) => (
                          <li key={i}>
                            • <strong>{ex.text}</strong> : {ex.reason}
                          </li>
                        ))}
                      </ul>
                    </Card>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      )}

      {/* Modal to create a new Wave */}
      <Modal
        isOpen={waveModalOpen}
        onClose={() => setWaveModalOpen(false)}
        title="Créer une nouvelle vague"
      >
        <form onSubmit={handleCreateWave} className="space-y-4">
          <Input
            label="Étiquette de la vague *"
            value={waveLabel}
            onChange={(e) => setWaveLabel(e.target.value)}
            placeholder="Ex : Vague 2 — Q1 2027"
            required
          />
          <Input
            label="Date de début (optionnelle)"
            type="datetime-local"
            value={waveStart}
            onChange={(e) => setWaveStart(e.target.value)}
          />
          <Input
            label="Date de fin (optionnelle)"
            type="datetime-local"
            value={waveEnd}
            onChange={(e) => setWaveEnd(e.target.value)}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setWaveModalOpen(false)}>
              Annuler
            </Button>
            <Button type="submit" loading={creatingWave}>
              Créer la vague
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
