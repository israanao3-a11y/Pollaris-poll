import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlignLeft,
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  Check,
  CheckSquare,
  ListChecks,
  ListOrdered,
  Pencil,
  Plus,
  SlidersHorizontal,
  Trash2,
} from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import BipolarSpectrum from '../components/BipolarSpectrum';
import AppShell from '../components/layout/AppShell';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import Input from '../components/ui/Input';

const WIZARD_STEPS = [
  { id: 1, title: 'Informations' },
  { id: 2, title: 'Types & Paramètres' },
  { id: 3, title: 'Questions' },
  { id: 4, title: 'Avancé' },
  { id: 5, title: 'Aperçu & Publication' },
];

const QUESTION_TYPES = [
  {
    value: 'bipolar',
    label: 'Bipolaire',
    description: 'Positionnement continu entre deux pôles',
    icon: SlidersHorizontal,
  },
  {
    value: 'multiple_choice',
    label: 'QCM',
    description: 'Choix multiples parmi plusieurs options',
    icon: CheckSquare,
  },
  {
    value: 'yes_no',
    label: 'Oui/Non',
    description: 'Choix binaire Oui ou Non automatique',
    icon: ListChecks,
  },
  {
    value: 'ranking',
    label: 'Classement',
    description: 'Ordonner les options par priorité',
    icon: ListOrdered,
  },
  {
    value: 'open_ended',
    label: 'Libre',
    description: 'Réponse textuelle ouverte',
    icon: AlignLeft,
  },
];

function createEmptyDraftQuestion() {
  return {
    text: '',
    question_type: 'bipolar',
    is_required: true,
    left_label: 'Télétravail',
    right_label: 'Présentiel',
    scale_min: 0,
    scale_max: 100,
    options: ['Option 1', 'Option 2'],
    allow_explanation: true,
  };
}

export default function CreateSurveyPage() {
  const navigate = useNavigate();
  const { addToast } = useToast();

  const [step, setStep] = useState(1);
  const [surveyId, setSurveyId] = useState(null);
  const [saving, setSaving] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [stepError, setStepError] = useState('');

  // Step 1 & 2 & 4 survey metadata
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('');
  const [visibility, setVisibility] = useState('public');
  const [isAnonymous, setIsAnonymous] = useState(false);
  const [isBlind, setIsBlind] = useState(false);
  const [oneResponsePerUser, setOneResponsePerUser] = useState(true);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [waveLabel, setWaveLabel] = useState('');
  const [isDemo, setIsDemo] = useState(false);

  // Step 3 questions
  const [questions, setQuestions] = useState([]);
  const [editingQuestionId, setEditingQuestionId] = useState(null);
  const [qForm, setQForm] = useState(createEmptyDraftQuestion);
  const [previewValue, setPreviewValue] = useState(50);

  useEffect(() => {
    const mid = Math.round((Number(qForm.scale_min) + Number(qForm.scale_max)) / 2);
    if (Number.isFinite(mid)) {
      setPreviewValue(mid);
    }
  }, [qForm.scale_min, qForm.scale_max]);

  const buildSurveyPayload = () => ({
    title: title.trim(),
    description: description.trim() || null,
    category: category.trim() || null,
    visibility,
    is_anonymous: isAnonymous,
    is_blind: isBlind,
    one_response_per_user: oneResponsePerUser,
    start_date: startDate ? new Date(startDate).toISOString() : null,
    end_date: endDate ? new Date(endDate).toISOString() : null,
    wave_label: waveLabel.trim() || null,
    is_demo: isDemo,
  });

  const ensureDraftSaved = async () => {
    setStepError('');
    if (!title.trim()) {
      setStepError('Le titre du sondage est obligatoire.');
      return null;
    }
    if (startDate && endDate && new Date(endDate) <= new Date(startDate)) {
      setStepError('La date de fin doit être postérieure à la date de début.');
      return null;
    }

    setSaving(true);
    try {
      const payload = buildSurveyPayload();
      if (!surveyId) {
        const res = await api.post('/surveys', payload);
        const created = res.data.survey;
        setSurveyId(created.id);
        return created.id;
      }
      await api.put(`/surveys/${surveyId}`, payload);
      return surveyId;
    } catch (err) {
      setStepError(extractErrorMessage(err));
      return null;
    } finally {
      setSaving(false);
    }
  };

  const handleNext = async () => {
    setStepError('');
    if (step === 1) {
      if (!title.trim()) {
        setStepError('Veuillez saisir un titre pour continuer.');
        return;
      }
      const id = await ensureDraftSaved();
      if (!id) return;
      setStep(2);
      return;
    }

    if (step === 2) {
      const id = await ensureDraftSaved();
      if (!id) return;
      setStep(3);
      return;
    }

    if (step === 3) {
      if (questions.length === 0) {
        setStepError('Ajoutez au moins une question avant de continuer.');
        return;
      }
      setStep(4);
      return;
    }

    if (step === 4) {
      const id = await ensureDraftSaved();
      if (!id) return;
      setStep(5);
    }
  };

  const handleSaveQuestion = async (e) => {
    e.preventDefault();
    setStepError('');
    const activeSurveyId = await ensureDraftSaved();
    if (!activeSurveyId) return;

    if (!qForm.text.trim()) {
      setStepError("L'énoncé de la question est obligatoire.");
      return;
    }

    const payload = {
      text: qForm.text.trim(),
      question_type: qForm.question_type,
      is_required: qForm.is_required,
    };

    if (qForm.question_type === 'bipolar') {
      if (!qForm.left_label.trim() || !qForm.right_label.trim()) {
        setStepError('Les libellés gauche et droite sont requis pour une question bipolaire.');
        return;
      }
      if (Number(qForm.scale_min) >= Number(qForm.scale_max)) {
        setStepError('La valeur minimale doit être inférieure à la valeur maximale.');
        return;
      }
      payload.left_label = qForm.left_label.trim();
      payload.right_label = qForm.right_label.trim();
      payload.scale_min = Number(qForm.scale_min);
      payload.scale_max = Number(qForm.scale_max);
    } else if (
      qForm.question_type === 'multiple_choice' ||
      qForm.question_type === 'ranking'
    ) {
      const cleanOpts = qForm.options.map((o) => o.trim()).filter(Boolean);
      if (cleanOpts.length < 2) {
        setStepError('Veuillez définir au moins 2 options valides.');
        return;
      }
      payload.options = cleanOpts;
    }

    setSaving(true);
    try {
      if (editingQuestionId) {
        const res = await api.put(`/questions/${editingQuestionId}`, payload);
        const updated = res.data.question;
        setQuestions((prev) =>
          prev.map((item) => (item.id === updated.id ? updated : item))
        );
        setEditingQuestionId(null);
        addToast('Question mise à jour.', 'success');
      } else {
        const res = await api.post(`/surveys/${activeSurveyId}/questions`, payload);
        setQuestions((prev) => [...prev, res.data.question]);
        addToast('Question ajoutée.', 'success');
      }
      setQForm(createEmptyDraftQuestion());
    } catch (err) {
      setStepError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleEditQuestion = (question) => {
    setEditingQuestionId(question.id);
    setQForm({
      text: question.text,
      question_type: question.question_type,
      is_required: question.is_required,
      left_label: question.left_label || 'Télétravail',
      right_label: question.right_label || 'Présentiel',
      scale_min: question.scale_min ?? 0,
      scale_max: question.scale_max ?? 100,
      options:
        question.options?.length >= 2
          ? question.options.map((o) => o.text)
          : ['Option 1', 'Option 2'],
      allow_explanation: true,
    });
  };

  const handleDeleteQuestion = async (questionId) => {
    setSaving(true);
    try {
      await api.delete(`/questions/${questionId}`);
      setQuestions((prev) => prev.filter((q) => q.id !== questionId));
      if (editingQuestionId === questionId) {
        setEditingQuestionId(null);
        setQForm(createEmptyDraftQuestion());
      }
      addToast('Question supprimée.', 'info');
    } catch (err) {
      setStepError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleMoveQuestion = async (index, direction) => {
    const targetIdx = index + direction;
    if (targetIdx < 0 || targetIdx >= questions.length || !surveyId) return;

    const reordered = [...questions];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(targetIdx, 0, moved);
    setQuestions(reordered);

    try {
      const res = await api.put(`/surveys/${surveyId}/questions/reorder`, {
        question_ids: reordered.map((q) => q.id),
      });
      setQuestions(res.data.questions);
    } catch (err) {
      setStepError(extractErrorMessage(err));
    }
  };

  const handleSaveDraftAndExit = async () => {
    const id = await ensureDraftSaved();
    if (id) {
      addToast('Brouillon enregistré.', 'success');
      navigate('/my-surveys');
    }
  };

  const handlePublish = async () => {
    const id = await ensureDraftSaved();
    if (!id) return;
    setPublishing(true);
    setStepError('');
    try {
      await api.post(`/surveys/${id}/publish`);
      addToast('Sondage publié avec succès !', 'success');
      navigate(`/surveys/${id}/results`);
    } catch (err) {
      setStepError(extractErrorMessage(err));
    } finally {
      setPublishing(false);
    }
  };

  return (
    <AppShell>
      {/* Header & Stepper */}
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white">Créer un sondage</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Studio de création en 5 étapes · Brouillon sauvegardé automatiquement
          </p>
        </div>
        {surveyId && (
          <Button variant="secondary" size="sm" onClick={handleSaveDraftAndExit} loading={saving}>
            Enregistrer en brouillon
          </Button>
        )}
      </div>

      {/* 5-step Indicator */}
      <div className="mb-8 grid grid-cols-2 sm:grid-cols-5 gap-2">
        {WIZARD_STEPS.map((item) => {
          const active = step === item.id;
          const done = step > item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                if (item.id < step || surveyId) setStep(item.id);
              }}
              className={`flex items-center gap-2 px-3 py-2.5 rounded-xl border text-xs font-semibold transition-all text-left ${
                active
                  ? 'bg-violet-primary/25 border-violet-glow text-white'
                  : done
                    ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-200'
                    : 'bg-white/5 border-border-subtle text-ink-muted'
              }`}
            >
              <span
                className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] shrink-0 ${
                  active
                    ? 'bg-violet-primary text-white'
                    : done
                      ? 'bg-emerald-500 text-white'
                      : 'bg-white/10'
                }`}
              >
                {done ? <Check className="w-3 h-3" /> : item.id}
              </span>
              <span className="truncate">{item.title}</span>
            </button>
          );
        })}
      </div>

      {stepError && (
        <div
          role="alert"
          className="mb-6 rounded-xl bg-rose-500/15 border border-rose-500/40 px-4 py-3 text-sm text-rose-200"
        >
          {stepError}
        </div>
      )}

      {/* STEP 1: Basic Info */}
      {step === 1 && (
        <Card className="max-w-3xl space-y-5">
          <h2 className="text-lg font-semibold text-white">1. Informations de base</h2>
          <Input
            label="Titre du sondage *"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Ex : Organisation du travail hybride 2026"
            required
          />
          <div>
            <label htmlFor="survey-desc" className="block text-sm font-medium text-slate-200 mb-1.5">
              Description
            </label>
            <textarea
              id="survey-desc"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Décrivez l'objectif de cette consultation..."
              className="w-full rounded-xl border border-border-subtle bg-midnight-deep/80 px-3.5 py-2.5 text-sm text-white placeholder:text-ink-subtle focus:outline-none focus:ring-2 focus:ring-violet-glow"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Catégorie"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              placeholder="Ex : RH, Tech, Société"
            />
            <div>
              <label htmlFor="survey-visibility" className="block text-sm font-medium text-slate-200 mb-1.5">
                Visibilité
              </label>
              <select
                id="survey-visibility"
                value={visibility}
                onChange={(e) => setVisibility(e.target.value)}
                className="w-full rounded-xl border border-border-subtle bg-midnight-deep/80 px-3.5 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-violet-glow"
              >
                <option value="public">Public (visible dans Explorer)</option>
                <option value="private">Privé (accès créateur uniquement)</option>
              </select>
            </div>
          </div>

          <div className="pt-2 flex justify-end">
            <Button onClick={handleNext} loading={saving}>
              Suivant
              <ArrowRight className="w-4 h-4" />
            </Button>
          </div>
        </Card>
      )}

      {/* STEP 2: Settings & Overview of Poll Types */}
      {step === 2 && (
        <Card className="max-w-4xl space-y-6">
          <div>
            <h2 className="text-lg font-semibold text-white">2. Paramètres & types de questions</h2>
            <p className="text-sm text-ink-muted mt-1">
              Configurez la confidentialité et découvrez les formats disponibles à l&apos;étape suivante.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <label className="flex items-start gap-3 rounded-xl bg-white/5 border border-border-subtle p-4 cursor-pointer">
              <input
                type="checkbox"
                checked={isAnonymous}
                onChange={(e) => setIsAnonymous(e.target.checked)}
                className="mt-1 accent-violet-500"
              />
              <div>
                <p className="text-sm font-semibold text-white">Sondage anonyme</p>
                <p className="text-xs text-ink-muted mt-0.5">
                  Les réponses utilisent un jeton haché sans lien utilisateur.
                </p>
              </div>
            </label>

            <label className="flex items-start gap-3 rounded-xl bg-white/5 border border-border-subtle p-4 cursor-pointer">
              <input
                type="checkbox"
                checked={isBlind}
                onChange={(e) => setIsBlind(e.target.checked)}
                className="mt-1 accent-violet-500"
              />
              <div>
                <p className="text-sm font-semibold text-white">Mode aveugle (Blind)</p>
                <p className="text-xs text-ink-muted mt-0.5">
                  Masque les résultats au public tant que le sondage reste ouvert.
                </p>
              </div>
            </label>

            <label className="flex items-start gap-3 rounded-xl bg-white/5 border border-border-subtle p-4 cursor-pointer">
              <input
                type="checkbox"
                checked={oneResponsePerUser}
                onChange={(e) => setOneResponsePerUser(e.target.checked)}
                className="mt-1 accent-violet-500"
              />
              <div>
                <p className="text-sm font-semibold text-white">Vote unique</p>
                <p className="text-xs text-ink-muted mt-0.5">
                  Empêche les participations multiples par participant.
                </p>
              </div>
            </label>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-slate-200 mb-3">
              Types de questions pris en charge
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
              {QUESTION_TYPES.map((t) => {
                const Icon = t.icon;
                return (
                  <div
                    key={t.value}
                    className="rounded-xl bg-white/5 border border-border-subtle p-3.5"
                  >
                    <Icon className="w-5 h-5 text-violet-soft mb-2" />
                    <p className="text-sm font-semibold text-white">{t.label}</p>
                    <p className="text-xs text-ink-muted mt-1">{t.description}</p>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            <Button variant="secondary" onClick={() => setStep(1)}>
              <ArrowLeft className="w-4 h-4" />
              Précédent
            </Button>
            <Button onClick={handleNext} loading={saving}>
              Suivant
              <ArrowRight className="w-4 h-4" />
            </Button>
          </div>
        </Card>
      )}

      {/* STEP 3: Questions (Mockup Layout: Left Dark Type Selector + Right White Question Editor) */}
      {step === 3 && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Left Dark Card: Type de sondage */}
            <Card className="lg:col-span-4 space-y-3" padding="p-5">
              <h2 className="text-base font-semibold text-white mb-3">Type de sondage</h2>
              <div className="space-y-2">
                {QUESTION_TYPES.map((qt) => {
                  const Icon = qt.icon;
                  const selected = qForm.question_type === qt.value;
                  return (
                    <button
                      key={qt.value}
                      type="button"
                      onClick={() =>
                        setQForm((prev) => ({ ...prev, question_type: qt.value }))
                      }
                      className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl border text-left transition-all cursor-pointer ${
                        selected
                          ? 'bg-gradient-to-r from-violet-primary to-indigo-600 border-violet-soft/50 text-white shadow-lg'
                          : 'bg-white/5 border-border-subtle text-ink-muted hover:text-white hover:bg-white/10'
                      }`}
                    >
                      <Icon className="w-5 h-5 shrink-0" />
                      <div>
                        <p className="text-sm font-semibold">{qt.label}</p>
                        <p className="text-[11px] opacity-80">{qt.description}</p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </Card>

            {/* Right White Surface Card: Question Editor */}
            <div className="lg:col-span-8 bg-white text-slate-900 rounded-2xl shadow-2xl border border-slate-200 p-6 space-y-5">
              <div className="flex items-center justify-between gap-2 border-b border-slate-200 pb-3">
                <h2 className="text-lg font-bold text-slate-900">
                  {editingQuestionId ? 'Modifier la question' : 'Question'}
                </h2>
                {editingQuestionId && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingQuestionId(null);
                      setQForm(createEmptyDraftQuestion());
                    }}
                    className="text-xs font-medium text-slate-500 hover:text-slate-800"
                  >
                    Annuler la modification
                  </button>
                )}
              </div>

              <form onSubmit={handleSaveQuestion} className="space-y-5">
                <Input
                  label="Intitulé de la question *"
                  surface="light"
                  value={qForm.text}
                  onChange={(e) => setQForm((p) => ({ ...p, text: e.target.value }))}
                  placeholder="Ex : Où situez-vous l'équilibre idéal pour l'équipe ?"
                  required
                />

                {qForm.question_type === 'bipolar' && (
                  <div className="space-y-4">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <Input
                        label="Libellé gauche *"
                        surface="light"
                        value={qForm.left_label}
                        onChange={(e) =>
                          setQForm((p) => ({ ...p, left_label: e.target.value }))
                        }
                      />
                      <Input
                        label="Libellé droite *"
                        surface="light"
                        value={qForm.right_label}
                        onChange={(e) =>
                          setQForm((p) => ({ ...p, right_label: e.target.value }))
                        }
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                      <Input
                        label="Échelle min"
                        type="number"
                        surface="light"
                        value={qForm.scale_min}
                        onChange={(e) =>
                          setQForm((p) => ({ ...p, scale_min: Number(e.target.value) }))
                        }
                      />
                      <Input
                        label="Échelle max"
                        type="number"
                        surface="light"
                        value={qForm.scale_max}
                        onChange={(e) =>
                          setQForm((p) => ({ ...p, scale_max: Number(e.target.value) }))
                        }
                      />
                    </div>

                    <div className="rounded-xl bg-slate-50 border border-slate-200 p-4">
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
                        Aperçu en direct
                      </p>
                      <BipolarSpectrum
                        leftLabel={qForm.left_label || 'Gauche'}
                        rightLabel={qForm.right_label || 'Droite'}
                        min={Number(qForm.scale_min)}
                        max={Number(qForm.scale_max)}
                        value={previewValue}
                        onChange={setPreviewValue}
                        mode="preview"
                        surface="light"
                        compact
                      />
                    </div>

                    <label className="flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={qForm.allow_explanation}
                        onChange={(e) =>
                          setQForm((p) => ({ ...p, allow_explanation: e.target.checked }))
                        }
                        className="accent-violet-600"
                      />
                      <span>Ajouter une explication optionnelle</span>
                    </label>
                  </div>
                )}

                {(qForm.question_type === 'multiple_choice' ||
                  qForm.question_type === 'ranking') && (
                  <div className="space-y-3">
                    <label className="block text-sm font-medium text-slate-700">
                      Options ({qForm.question_type === 'ranking' ? 'à classer' : 'QCM'})
                    </label>
                    {qForm.options.map((opt, idx) => (
                      <div key={idx} className="flex items-center gap-2">
                        <input
                          type="text"
                          value={opt}
                          onChange={(e) => {
                            const updated = [...qForm.options];
                            updated[idx] = e.target.value;
                            setQForm((p) => ({ ...p, options: updated }));
                          }}
                          placeholder={`Option ${idx + 1}`}
                          className="flex-1 rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-violet-500/30"
                        />
                        {qForm.options.length > 2 && (
                          <button
                            type="button"
                            onClick={() =>
                              setQForm((p) => ({
                                ...p,
                                options: p.options.filter((_, i) => i !== idx),
                              }))
                            }
                            aria-label="Supprimer l'option"
                            className="p-2 text-slate-400 hover:text-rose-600"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        )}
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={() =>
                        setQForm((p) => ({
                          ...p,
                          options: [...p.options, `Option ${p.options.length + 1}`],
                        }))
                      }
                      className="inline-flex items-center gap-1.5 text-xs font-semibold text-violet-600 hover:text-violet-800"
                    >
                      <Plus className="w-4 h-4" />
                      Ajouter une option
                    </button>
                  </div>
                )}

                {qForm.question_type === 'yes_no' && (
                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm text-slate-600">
                    Les deux options <strong>Oui</strong> et <strong>Non</strong> sont générées automatiquement.
                  </div>
                )}

                {qForm.question_type === 'open_ended' && (
                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm text-slate-600">
                    Les participants pourront saisir un texte libre (1 à 2000 caractères).
                  </div>
                )}

                <label className="flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={qForm.is_required}
                    onChange={(e) =>
                      setQForm((p) => ({ ...p, is_required: e.target.checked }))
                    }
                    className="accent-violet-600"
                  />
                  <span>Question obligatoire</span>
                </label>

                <div className="flex items-center justify-end gap-3 pt-2 border-t border-slate-200">
                  <Button type="submit" variant="light" loading={saving}>
                    <Plus className="w-4 h-4" />
                    {editingQuestionId ? 'Enregistrer la question' : 'Ajouter la question'}
                  </Button>
                </div>
              </form>
            </div>
          </div>

          {/* List of Added Questions with Reorder / Edit / Delete */}
          <Card>
            <h3 className="text-base font-semibold text-white mb-4">
              Questions du sondage ({questions.length})
            </h3>
            {questions.length === 0 ? (
              <p className="text-sm text-ink-muted">
                Aucune question ajoutée pour le moment. Utilisez l&apos;éditeur ci-dessus pour ajouter votre première question.
              </p>
            ) : (
              <ul className="space-y-3">
                {questions.map((q, idx) => (
                  <li
                    key={q.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white/5 border border-border-subtle px-4 py-3"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-white">
                        {idx + 1}. {q.text}
                      </p>
                      <p className="text-xs text-ink-muted mt-0.5">
                        Type : {q.question_type} {q.is_required ? '· Obligatoire' : '· Optionnelle'}
                      </p>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={idx === 0}
                        onClick={() => handleMoveQuestion(idx, -1)}
                        aria-label="Monter la question"
                        className="p-2 rounded-lg text-ink-muted hover:text-white hover:bg-white/10 disabled:opacity-30"
                      >
                        <ArrowUp className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        disabled={idx === questions.length - 1}
                        onClick={() => handleMoveQuestion(idx, 1)}
                        aria-label="Descendre la question"
                        className="p-2 rounded-lg text-ink-muted hover:text-white hover:bg-white/10 disabled:opacity-30"
                      >
                        <ArrowDown className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleEditQuestion(q)}
                        aria-label="Modifier la question"
                        className="p-2 rounded-lg text-ink-muted hover:text-violet-soft hover:bg-white/10"
                      >
                        <Pencil className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteQuestion(q.id)}
                        aria-label="Supprimer la question"
                        className="p-2 rounded-lg text-ink-muted hover:text-rose-400 hover:bg-white/10"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}

            <div className="mt-6 flex items-center justify-between">
              <Button variant="secondary" onClick={() => setStep(2)}>
                <ArrowLeft className="w-4 h-4" />
                Précédent
              </Button>
              <Button onClick={handleNext}>
                Suivant
                <ArrowRight className="w-4 h-4" />
              </Button>
            </div>
          </Card>
        </div>
      )}

      {/* STEP 4: Advanced Settings */}
      {step === 4 && (
        <Card className="max-w-3xl space-y-5">
          <h2 className="text-lg font-semibold text-white">4. Paramètres avancés</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Date de début (optionnelle)"
              type="datetime-local"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
            />
            <Input
              label="Date de fin (optionnelle)"
              type="datetime-local"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
          <Input
            label="Étiquette de vague (optionnelle)"
            value={waveLabel}
            onChange={(e) => setWaveLabel(e.target.value)}
            placeholder="Ex : Vague 1 — T4 2026"
          />
          <label className="flex items-center gap-3 rounded-xl bg-white/5 border border-border-subtle p-4 cursor-pointer">
            <input
              type="checkbox"
              checked={isDemo}
              onChange={(e) => setIsDemo(e.target.checked)}
              className="accent-violet-500"
            />
            <div>
              <p className="text-sm font-semibold text-white">Sondage de démonstration</p>
              <p className="text-xs text-ink-muted">
                Sera compté séparément des métriques de production.
              </p>
            </div>
          </label>

          <div className="flex items-center justify-between pt-2">
            <Button variant="secondary" onClick={() => setStep(3)}>
              <ArrowLeft className="w-4 h-4" />
              Précédent
            </Button>
            <Button onClick={handleNext} loading={saving}>
              Suivant
              <ArrowRight className="w-4 h-4" />
            </Button>
          </div>
        </Card>
      )}

      {/* STEP 5: Preview and Publish */}
      {step === 5 && (
        <Card className="max-w-4xl space-y-6">
          <div>
            <h2 className="text-xl font-bold text-white">5. Aperçu et publication</h2>
            <p className="text-sm text-ink-muted mt-1">
              Vérifiez votre sondage avant de le rendre accessible aux participants.
            </p>
          </div>

          <div className="rounded-xl bg-white/5 border border-border-subtle p-5 space-y-2">
            <h3 className="text-lg font-bold text-white">{title}</h3>
            {description && <p className="text-sm text-ink-muted">{description}</p>}
            <p className="text-xs text-violet-soft">
              Visibilité : {visibility === 'public' ? 'Public' : 'Privé'} ·{' '}
              {isAnonymous ? 'Anonyme' : 'Authentifié'} ·{' '}
              {isBlind ? 'Aveugle' : 'Résultats directs'}
            </p>
          </div>

          <div className="space-y-4">
            {questions.map((q, idx) => (
              <div
                key={q.id}
                className="rounded-xl bg-white/5 border border-border-subtle p-4 space-y-3"
              >
                <p className="text-sm font-semibold text-white">
                  {idx + 1}. {q.text}
                </p>
                {q.question_type === 'bipolar' && (
                  <BipolarSpectrum
                    leftLabel={q.left_label}
                    rightLabel={q.right_label}
                    min={q.scale_min}
                    max={q.scale_max}
                    value={Math.round((q.scale_min + q.scale_max) / 2)}
                    mode="readonly"
                  />
                )}
                {q.options?.length > 0 && (
                  <ul className="flex flex-wrap gap-2">
                    {q.options.map((o) => (
                      <li
                        key={o.id}
                        className="px-3 py-1 rounded-lg bg-midnight-deep text-xs text-slate-200 border border-border-subtle"
                      >
                        {o.text}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <Button variant="secondary" onClick={() => setStep(4)}>
              <ArrowLeft className="w-4 h-4" />
              Précédent
            </Button>
            <div className="flex items-center gap-3">
              <Button variant="secondary" onClick={handleSaveDraftAndExit} loading={saving}>
                Enregistrer en brouillon
              </Button>
              <Button onClick={handlePublish} loading={publishing}>
                Créer le sondage
              </Button>
            </div>
          </div>
        </Card>
      )}
    </AppShell>
  );
}
