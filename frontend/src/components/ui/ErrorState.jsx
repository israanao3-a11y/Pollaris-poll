import { AlertTriangle } from 'lucide-react';
import Button from './Button';

export default function ErrorState({
  title = 'Impossible de charger les données',
  message = 'Une erreur est survenue lors de la communication avec le serveur.',
  onRetry,
}) {
  return (
    <div
      role="alert"
      className="glass-card rounded-2xl border-rose-500/30 p-8 text-center flex flex-col items-center justify-center"
    >
      <div className="w-12 h-12 rounded-2xl bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-rose-400 mb-4">
        <AlertTriangle className="w-6 h-6" />
      </div>
      <h3 className="text-base font-semibold text-white">{title}</h3>
      <p className="mt-1.5 text-sm text-ink-muted max-w-md">{message}</p>
      {onRetry && (
        <Button variant="secondary" className="mt-5" onClick={onRetry}>
          Réessayer
        </Button>
      )}
    </div>
  );
}
