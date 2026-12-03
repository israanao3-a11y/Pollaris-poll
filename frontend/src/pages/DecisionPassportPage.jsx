import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Download, FileBadge2 } from 'lucide-react';
import api, { extractErrorCode, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import AppShell from '../components/layout/AppShell';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import ErrorState from '../components/ui/ErrorState';
import Loader from '../components/ui/Loader';
import { formatConsensusClassificationFr, formatDateFr } from '../utils/formatters';

export default function DecisionPassportPage() {
  const { id } = useParams();
  const { addToast } = useToast();

  const [passport, setPassport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [downloading, setDownloading] = useState(false);

  const loadPassport = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get(`/surveys/${id}/decision-passport`);
      setPassport(res.data);
    } catch (err) {
      if (extractErrorCode(err) === 'BLIND_RESULTS_HIDDEN') {
        setError('Ce sondage aveugle masque son passeport de décision jusqu’à sa clôture.');
      } else {
        setError(extractErrorMessage(err));
      }
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadPassport();
  }, [loadPassport]);

  const handleDownloadPdf = async () => {
    setDownloading(true);
    try {
      const res = await api.get(`/surveys/${id}/decision-passport?format=pdf`, {
        responseType: 'blob',
      });
      const blob = new Blob([res.data], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `polaris-decision-passport-${id}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      addToast('Passeport PDF téléchargé.', 'success');
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setDownloading(false);
    }
  };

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
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <FileBadge2 className="w-6 h-6 text-violet-soft" />
            Passeport de décision
          </h1>
        </div>

        {passport && (
          <Button size="sm" onClick={handleDownloadPdf} loading={downloading}>
            <Download className="w-4 h-4" />
            Télécharger le rapport PDF
          </Button>
        )}
      </div>

      {loading ? (
        <Loader label="Génération du passeport de décision..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadPassport} />
      ) : (
        passport && (
          <div className="space-y-6">
            <Card className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <span className="text-xs font-semibold uppercase tracking-wider text-violet-soft">
                    {passport.category || 'Général'}
                  </span>
                  <h2 className="text-2xl font-bold text-white mt-1">{passport.title}</h2>
                  {passport.description && (
                    <p className="text-sm text-ink-muted mt-1">{passport.description}</p>
                  )}
                </div>
                <span className="text-xs text-ink-muted">
                  Généré le {formatDateFr(passport.generated_at)}
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-4 border-t border-border-subtle">
                <div className="rounded-xl bg-white/5 p-3.5">
                  <p className="text-xs text-ink-muted">Participants</p>
                  <p className="text-2xl font-bold text-white mt-1">{passport.participants}</p>
                </div>
                <div className="rounded-xl bg-white/5 p-3.5">
                  <p className="text-xs text-ink-muted">Questions</p>
                  <p className="text-2xl font-bold text-white mt-1">
                    {passport.number_of_questions}
                  </p>
                </div>
                <div className="rounded-xl bg-white/5 p-3.5">
                  <p className="text-xs text-ink-muted">Consensus global</p>
                  <p className="text-2xl font-bold text-violet-soft mt-1">
                    {passport.consensus_summary.overall_score !== null
                      ? `${passport.consensus_summary.overall_score}/100`
                      : 'N/A'}
                  </p>
                  <p className="text-xs text-ink-muted">
                    {formatConsensusClassificationFr(
                      passport.consensus_summary.overall_classification
                    )}
                  </p>
                </div>
              </div>
            </Card>

            <Card>
              <h3 className="text-base font-semibold text-white mb-3">
                Observations statistiques
              </h3>
              <ul className="space-y-2 text-sm text-slate-200">
                {passport.statistical_observations.map((obs, idx) => (
                  <li key={idx} className="rounded-xl bg-white/5 border border-border-subtle px-4 py-2.5">
                    {obs}
                  </li>
                ))}
              </ul>
              <p className="mt-4 text-xs text-ink-subtle">{passport.data_source_note}</p>
            </Card>
          </div>
        )
      )}
    </AppShell>
  );
}
