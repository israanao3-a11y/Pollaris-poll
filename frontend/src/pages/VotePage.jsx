import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Clock,
  Lock,
  ShieldAlert,
} from 'lucide-react';
import api, { extractErrorCode, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import BipolarSpectrum from '../components/BipolarSpectrum';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import ErrorState from '../components/ui/ErrorState';
import Loader from '../components/ui/Loader';
import { getParticipationTokenKey } from '../utils/formatters';

function getSurveyAvailabilityState(survey, hasParticipated) {
  if (!survey) return { canVote: false, reason: '' };
  if (hasParticipated) {
    return {
      canVote: false,
      title: 'Participation déjà enregistrée',
      reason: 'Vous avez déjà soumis votre réponse à ce sondage.',
    };
  }
  if (survey.status === 'draft') {
    return {
      canVote: false,
      title: 'Sondage en brouillon',
      reason: "Ce sondage n'a pas encore été publié.",
    };
  }
  if (survey.status === 'closed') {
    return {
      canVote: false,
      title: 'Sondage clôturé',
      reason: "Ce sondage est terminé et n'accepte plus de nouvelles réponses.",
    };
  }
  const now = Date.now();
  if (survey.start_date && now < new Date(survey.start_date).getTime()) {
    return {
      canVote: false,
      title: 'Sondage non démarré',
      reason: "La période d'ouverture de ce sondage n'a pas encore commencé.",
    };
  }
  if (survey.end_date && now > new Date(survey.end_date).getTime()) {
    return {
      canVote: false,
      title: 'Sondage expiré',
      reason: 'La date limite de participation est dépassée.',
    };
  }
  return { canVote: true, reason: '' };
}

export default function VotePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const { addToast } = useToast();

  const [survey, setSurvey] = useState(null);
  const [hasParticipated, setHasParticipated] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  // Answers state keyed by question.id
  const [answers, setAnswers] = useState({});
  const [reviewing, setReviewing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');
  const [submitted, setSubmitted] = useState(false);

  const loadSurveyAndStatus = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const savedToken = localStorage.getItem(getParticipationTokenKey(id));
      const headers = savedToken ? { 'X-Participation-Token': savedToken } : {};

      const [surveyRes, statusRes] = await Promise.all([
        api.get(`/surveys/${id}`),
        api.get(`/surveys/${id}/participation-status`, { headers }),
      ]);

      const fetchedSurvey = surveyRes.data.survey;
      setSurvey(fetchedSurvey);
      setHasParticipated(Boolean(statusRes.data.has_participated));

      const initialAnswers = {};
      for (const q of fetchedSurvey.questions || []) {
        if (q.question_type === 'bipolar') {
          initialAnswers[q.id] = {
            numeric_value: Math.round((q.scale_min + q.scale_max) / 2),
            explanation: '',
          };
        } else if (q.question_type === 'multiple_choice') {
          initialAnswers[q.id] = { option_ids: [] };
        } else if (q.question_type === 'yes_no') {
          initialAnswers[q.id] = { option_id: null };
        } else if (q.question_type === 'ranking') {
          initialAnswers[q.id] = { option_ids: (q.options || []).map((o) => o.id) };
        } else if (q.question_type === 'open_ended') {
          initialAnswers[q.id] = { text_value: '' };
        }
      }
      setAnswers(initialAnswers);
    } catch (err) {
      setLoadError(extractErrorMessage(err, 'Impossible de charger ce sondage.'));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadSurveyAndStatus();
  }, [loadSurveyAndStatus]);

  const buildSubmissionPayload = () => {
    const payloadAnswers = [];
    for (const q of survey.questions || []) {
      const val = answers[q.id] || {};
      if (q.question_type === 'bipolar') {
        const entry = {
          question_id: q.id,
          numeric_value: Number(val.numeric_value),
        };
        if (val.explanation?.trim()) {
          entry.explanation = val.explanation.trim();
        }
        payloadAnswers.push(entry);
      } else if (q.question_type === 'multiple_choice') {
        if (val.option_ids?.length > 0) {
          payloadAnswers.push({ question_id: q.id, option_ids: val.option_ids });
        }
      } else if (q.question_type === 'yes_no') {
        if (val.option_id !== null && val.option_id !== undefined) {
          payloadAnswers.push({ question_id: q.id, option_id: val.option_id });
        }
      } else if (q.question_type === 'ranking') {
        payloadAnswers.push({ question_id: q.id, option_ids: val.option_ids || [] });
      } else if (q.question_type === 'open_ended') {
        if (val.text_value?.trim()) {
          payloadAnswers.push({ question_id: q.id, text_value: val.text_value.trim() });
        }
      }
    }
    return { answers: payloadAnswers };
  };

  const validateBeforeReview = () => {
    setSubmitError('');
    for (const q of survey.questions || []) {
      if (!q.is_required) continue;
      const val = answers[q.id] || {};
      if (q.question_type === 'multiple_choice' && (!val.option_ids || val.option_ids.length === 0)) {
        setSubmitError(`Veuillez sélectionner au moins une option pour « ${q.text} ».`);
        return false;
      }
      if (q.question_type === 'yes_no' && !val.option_id) {
        setSubmitError(`Veuillez choisir Oui ou Non pour « ${q.text} ».`);
        return false;
      }
      if (q.question_type === 'open_ended' && !val.text_value?.trim()) {
        setSubmitError(`Veuillez saisir une réponse pour « ${q.text} ».`);
        return false;
      }
    }
    return true;
  };

  const handleConfirmSubmit = async () => {
    setSubmitting(true);
    setSubmitError('');
    try {
      const savedToken = localStorage.getItem(getParticipationTokenKey(id));
      const headers = savedToken ? { 'X-Participation-Token': savedToken } : {};
      const res = await api.post(
        `/surveys/${id}/responses`,
        buildSubmissionPayload(),
        { headers }
      );
      if (res.data.participation_token) {
        localStorage.setItem(getParticipationTokenKey(id), res.data.participation_token);
      }
      setSubmitted(true);
      setHasParticipated(true);
      addToast('Votre vote a bien été enregistré !', 'success');
    } catch (err) {
      const code = extractErrorCode(err);
      if (code === 'CONFLICT') {
        setHasParticipated(true);
      }
      setSubmitError(extractErrorMessage(err));
      setReviewing(false);
    } finally {
      setSubmitting(false);
    }
  };

  const moveRankOption = (questionId, index, dir) => {
    setAnswers((prev) => {
      const current = [...(prev[questionId]?.option_ids || [])];
      const nextIdx = index + dir;
      if (nextIdx < 0 || nextIdx >= current.length) return prev;
      const [item] = current.splice(index, 1);
      current.splice(nextIdx, 0, item);
      return { ...prev, [questionId]: { ...prev[questionId], option_ids: current } };
    });
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center px-4">
        <Loader label="Chargement du sondage..." />
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="min-h-screen flex items-center justify-center px-4">
        <div className="max-w-lg w-full">
          <ErrorState message={loadError} onRetry={loadSurveyAndStatus} />
        </div>
      </div>
    );
  }

  const availability = getSurveyAvailabilityState(survey, hasParticipated);
  const needsLogin = !survey.is_anonymous && !isAuthenticated;

  return (
    <div className="min-h-screen flex flex-col px-4 py-6 sm:px-8">
      {/* Top Bar: Back Arrow Top Left, Lock Badge Top Right */}
      <div className="max-w-3xl w-full mx-auto flex items-center justify-between gap-4 mb-8">
        <button
          type="button"
          onClick={() => navigate(-1)}
          aria-label="Retour"
          className="inline-flex items-center gap-2 px-3 py-2 rounded-xl bg-white/5 border border-border-subtle text-sm text-slate-200 hover:bg-white/10"
        >
          <ArrowLeft className="w-4 h-4" />
          Retour
        </button>

        <div className="flex items-center gap-2">
          {survey.is_demo && (
            <span className="inline-flex items-center px-3 py-1.5 rounded-full bg-amber-500/15 border border-amber-400/30 text-xs font-semibold text-amber-300">
              Démo
            </span>
          )}
          {survey.is_anonymous && (
            <span className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-violet-500/20 border border-violet-400/40 text-xs font-semibold text-violet-200">
              <Lock className="w-3.5 h-3.5" />
              Sondage anonyme
            </span>
          )}
        </div>
      </div>

      <div className="max-w-3xl w-full mx-auto flex-1">
        {submitted ? (
          <Card className="text-center py-12 space-y-5">
            <div className="w-16 h-16 rounded-2xl bg-emerald-500/20 border border-emerald-400/30 flex items-center justify-center text-emerald-300 mx-auto">
              <CheckCircle2 className="w-9 h-9" />
            </div>
            <h1 className="text-2xl font-bold text-white">Merci pour votre participation !</h1>
            <p className="text-sm text-ink-muted max-w-md mx-auto">
              Votre contribution pour « {survey.title} » a été enregistrée de manière sécurisée.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
              <Link to={`/surveys/${id}/results`}>
                <Button>Voir les résultats</Button>
              </Link>
              <Link to="/explore">
                <Button variant="secondary">Explorer d&apos;autres sondages</Button>
              </Link>
            </div>
          </Card>
        ) : !availability.canVote ? (
          <Card className="text-center py-12 space-y-4">
            <div className="w-14 h-14 rounded-2xl bg-amber-500/15 border border-amber-400/30 flex items-center justify-center text-amber-300 mx-auto">
              <Clock className="w-7 h-7" />
            </div>
            <h1 className="text-2xl font-bold text-white">{availability.title}</h1>
            <p className="text-sm text-ink-muted max-w-md mx-auto">{availability.reason}</p>
            <div className="flex justify-center gap-3 pt-2">
              <Link to={`/surveys/${id}/results`}>
                <Button variant="secondary">Voir les résultats</Button>
              </Link>
              <Link to="/explore">
                <Button>Retour à l&apos;explorateur</Button>
              </Link>
            </div>
          </Card>
        ) : needsLogin ? (
          <Card className="text-center py-12 space-y-4">
            <div className="w-14 h-14 rounded-2xl bg-violet-500/20 border border-violet-400/30 flex items-center justify-center text-violet-300 mx-auto">
              <ShieldAlert className="w-7 h-7" />
            </div>
            <h1 className="text-2xl font-bold text-white">Connexion requise</h1>
            <p className="text-sm text-ink-muted max-w-md mx-auto">
              Ce sondage nominatif nécessite d&apos;être connecté pour garantir un vote unique.
            </p>
            <Link to="/login" state={{ from: { pathname: `/surveys/${id}/vote` } }}>
              <Button>Se connecter pour voter</Button>
            </Link>
          </Card>
        ) : reviewing ? (
          /* Review Step Before Final Submission */
          <Card className="space-y-6">
            <div>
              <h1 className="text-2xl font-bold text-white">Vérifiez vos réponses</h1>
              <p className="text-sm text-ink-muted mt-1">
                Confirmez votre sélection avant l&apos;envoi définitif.
              </p>
            </div>

            {submitError && (
              <div
                role="alert"
                className="rounded-xl bg-rose-500/15 border border-rose-500/40 px-4 py-3 text-sm text-rose-200"
              >
                {submitError}
              </div>
            )}

            <div className="space-y-3">
              {(survey.questions || []).map((q, idx) => {
                const val = answers[q.id] || {};
                let summary = 'Non renseigné';
                if (q.question_type === 'bipolar') {
                  summary = `${val.numeric_value} / ${q.scale_max}`;
                  if (val.explanation?.trim()) summary += ` — « ${val.explanation.trim()} »`;
                } else if (q.question_type === 'multiple_choice') {
                  const labels = (q.options || [])
                    .filter((o) => val.option_ids?.includes(o.id))
                    .map((o) => o.text);
                  summary = labels.length ? labels.join(', ') : 'Aucune option';
                } else if (q.question_type === 'yes_no') {
                  const chosen = (q.options || []).find((o) => o.id === val.option_id);
                  summary = chosen ? chosen.text : 'Non renseigné';
                } else if (q.question_type === 'ranking') {
                  const optMap = Object.fromEntries((q.options || []).map((o) => [o.id, o.text]));
                  summary = (val.option_ids || []).map((oid, i) => `${i + 1}. ${optMap[oid]}`).join(' · ');
                } else if (q.question_type === 'open_ended') {
                  summary = val.text_value?.trim() || 'Vide';
                }
                return (
                  <div
                    key={q.id}
                    className="rounded-xl bg-white/5 border border-border-subtle p-4"
                  >
                    <p className="text-sm font-semibold text-white">
                      {idx + 1}. {q.text}
                    </p>
                    <p className="text-sm text-violet-soft mt-1">{summary}</p>
                  </div>
                );
              })}
            </div>

            <div className="flex items-center justify-between gap-3 pt-2">
              <Button variant="secondary" onClick={() => setReviewing(false)}>
                Modifier mes choix
              </Button>
              <Button onClick={handleConfirmSubmit} loading={submitting}>
                Confirmer et envoyer
                <ArrowRight className="w-4 h-4" />
              </Button>
            </div>
          </Card>
        ) : (
          /* Active Voting View matching Mockup */
          <div className="space-y-6">
            <div className="text-center space-y-2 mb-6">
              <p className="text-xs font-semibold uppercase tracking-widest text-violet-soft">
                {survey.title}
              </p>
              <h1 className="text-3xl sm:text-4xl font-bold text-white">Votre avis compte !</h1>
              <p className="text-sm sm:text-base text-ink-muted">
                Choisissez une position sur l&apos;échelle
              </p>
            </div>

            {submitError && (
              <div
                role="alert"
                className="rounded-xl bg-rose-500/15 border border-rose-500/40 px-4 py-3 text-sm text-rose-200"
              >
                {submitError}
              </div>
            )}

            <div className="space-y-6">
              {(survey.questions || []).map((q, idx) => {
                const val = answers[q.id] || {};
                return (
                  <Card key={q.id} className="space-y-5">
                    <div className="flex items-start justify-between gap-3">
                      <h2 className="text-lg font-semibold text-white">
                        {idx + 1}. {q.text}
                      </h2>
                      {q.is_required && (
                        <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-violet-500/20 text-violet-300 shrink-0">
                          Requis
                        </span>
                      )}
                    </div>

                    {q.question_type === 'bipolar' && (
                      <BipolarSpectrum
                        leftLabel={q.left_label}
                        rightLabel={q.right_label}
                        min={q.scale_min}
                        max={q.scale_max}
                        value={val.numeric_value}
                        onChange={(nextNum) =>
                          setAnswers((prev) => ({
                            ...prev,
                            [q.id]: { ...prev[q.id], numeric_value: nextNum },
                          }))
                        }
                        mode="vote"
                        showExplanation
                        explanation={val.explanation || ''}
                        onExplanationChange={(nextExp) =>
                          setAnswers((prev) => ({
                            ...prev,
                            [q.id]: { ...prev[q.id], explanation: nextExp },
                          }))
                        }
                      />
                    )}

                    {q.question_type === 'multiple_choice' && (
                      <div className="space-y-2">
                        {(q.options || []).map((opt) => {
                          const checked = val.option_ids?.includes(opt.id) || false;
                          return (
                            <label
                              key={opt.id}
                              className={`flex items-center gap-3 rounded-xl border px-4 py-3 cursor-pointer transition-colors ${
                                checked
                                  ? 'bg-violet-500/20 border-violet-glow text-white'
                                  : 'bg-white/5 border-border-subtle text-slate-200 hover:bg-white/10'
                              }`}
                            >
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={() =>
                                  setAnswers((prev) => {
                                    const current = prev[q.id]?.option_ids || [];
                                    const next = checked
                                      ? current.filter((x) => x !== opt.id)
                                      : [...current, opt.id];
                                    return { ...prev, [q.id]: { option_ids: next } };
                                  })
                                }
                                className="accent-violet-500"
                              />
                              <span className="text-sm">{opt.text}</span>
                            </label>
                          );
                        })}
                      </div>
                    )}

                    {q.question_type === 'yes_no' && (
                      <div className="grid grid-cols-2 gap-3">
                        {(q.options || []).map((opt) => {
                          const chosen = val.option_id === opt.id;
                          return (
                            <button
                              key={opt.id}
                              type="button"
                              onClick={() =>
                                setAnswers((prev) => ({
                                  ...prev,
                                  [q.id]: { option_id: opt.id },
                                }))
                              }
                              className={`rounded-xl border px-4 py-3 text-sm font-semibold transition-all cursor-pointer ${
                                chosen
                                  ? 'bg-violet-primary text-white border-violet-soft shadow-lg'
                                  : 'bg-white/5 border-border-subtle text-slate-200 hover:bg-white/10'
                              }`}
                            >
                              {opt.text}
                            </button>
                          );
                        })}
                      </div>
                    )}

                    {q.question_type === 'ranking' && (
                      <div className="space-y-2">
                        {(val.option_ids || []).map((oid, rIdx) => {
                          const opt = (q.options || []).find((o) => o.id === oid);
                          if (!opt) return null;
                          return (
                            <div
                              key={oid}
                              className="flex items-center justify-between gap-3 rounded-xl bg-white/5 border border-border-subtle px-4 py-2.5"
                            >
                              <span className="text-sm text-white">
                                <strong className="text-violet-soft mr-2">#{rIdx + 1}</strong>
                                {opt.text}
                              </span>
                              <div className="flex items-center gap-1">
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  disabled={rIdx === 0}
                                  onClick={() => moveRankOption(q.id, rIdx, -1)}
                                  aria-label="Monter dans le classement"
                                >
                                  ↑
                                </Button>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  disabled={rIdx === (val.option_ids || []).length - 1}
                                  onClick={() => moveRankOption(q.id, rIdx, 1)}
                                  aria-label="Descendre dans le classement"
                                >
                                  ↓
                                </Button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {q.question_type === 'open_ended' && (
                      <textarea
                        rows={4}
                        maxLength={2000}
                        value={val.text_value || ''}
                        onChange={(e) =>
                          setAnswers((prev) => ({
                            ...prev,
                            [q.id]: { text_value: e.target.value },
                          }))
                        }
                        placeholder="Écrivez votre réponse ici..."
                        className="w-full rounded-xl border border-border-subtle bg-midnight-deep/80 px-3.5 py-2.5 text-sm text-white placeholder:text-ink-subtle focus:outline-none focus:ring-2 focus:ring-violet-glow"
                      />
                    )}
                  </Card>
                );
              })}
            </div>

            <div className="flex justify-center pt-4 pb-8">
              <Button
                size="lg"
                onClick={() => {
                  if (validateBeforeReview()) setReviewing(true);
                }}
              >
                Soumettre mon vote
                <ArrowRight className="w-4 h-4" />
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
