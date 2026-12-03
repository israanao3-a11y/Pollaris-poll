import { useId } from 'react';

export default function Input({
  label,
  error,
  surface = 'dark',
  className = '',
  id: providedId,
  ...rest
}) {
  const generatedId = useId();
  const id = providedId || generatedId;

  const surfaceClass =
    surface === 'light'
      ? 'bg-slate-50 text-slate-900 border-slate-300 placeholder:text-slate-400 focus:border-violet-600 focus:ring-violet-500/30'
      : 'bg-midnight-deep/80 text-white border-border-subtle placeholder:text-ink-subtle focus:border-violet-glow focus:ring-violet-glow/30';

  const labelClass = surface === 'light' ? 'text-slate-700' : 'text-slate-200';

  return (
    <div className="w-full">
      {label && (
        <label htmlFor={id} className={`block text-sm font-medium mb-1.5 ${labelClass}`}>
          {label}
        </label>
      )}
      <input
        id={id}
        className={`w-full rounded-xl border px-3.5 py-2.5 text-sm transition-colors focus:outline-none focus:ring-2 ${surfaceClass} ${
          error ? 'border-rose-500 focus:border-rose-500 focus:ring-rose-500/30' : ''
        } ${className}`}
        {...rest}
      />
      {error && <p className="mt-1.5 text-xs text-rose-400">{error}</p>}
    </div>
  );
}
