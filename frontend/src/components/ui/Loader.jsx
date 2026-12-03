import { Loader2 } from 'lucide-react';

export default function Loader({ label = 'Chargement en cours...', className = '' }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex flex-col items-center justify-center py-12 text-ink-muted ${className}`}
    >
      <Loader2 className="w-8 h-8 animate-spin text-violet-soft mb-3" />
      <p className="text-sm">{label}</p>
    </div>
  );
}
