import { useCallback, useRef } from 'react';

const MAX_EXPLANATION_LENGTH = 500;

export default function BipolarSpectrum({
  leftLabel = 'Option A',
  rightLabel = 'Option B',
  min = 0,
  max = 100,
  value,
  onChange,
  mode = 'vote',
  explanation = '',
  onExplanationChange,
  showExplanation = false,
  surface = 'dark',
  compact = false,
}) {
  const trackRef = useRef(null);
  const midpoint = (min + max) / 2;
  const numericVal =
    typeof value === 'number' && Number.isFinite(value) ? value : midpoint;
  const clampedValue = Math.max(min, Math.min(max, Math.round(numericVal)));
  const span = max - min || 1;
  const percentage = ((clampedValue - min) / span) * 100;
  const isInteractive = mode !== 'readonly';

  const commitValue = useCallback(
    (nextVal) => {
      if (!isInteractive || !onChange) return;
      const clamped = Math.max(min, Math.min(max, Math.round(nextVal)));
      onChange(clamped);
    },
    [isInteractive, min, max, onChange]
  );

  const updateFromClientX = useCallback(
    (clientX) => {
      if (!trackRef.current || !isInteractive) return;
      const rect = trackRef.current.getBoundingClientRect();
      if (!rect.width) return;
      const ratio = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
      commitValue(min + ratio * span);
    },
    [commitValue, isInteractive, min, span]
  );

  const handlePointerDown = (e) => {
    if (!isInteractive) return;
    e.preventDefault();
    e.currentTarget.focus();
    updateFromClientX(e.clientX);

    const handleMove = (moveEvent) => {
      updateFromClientX(moveEvent.clientX);
    };
    const handleUp = () => {
      window.removeEventListener('pointermove', handleMove);
      window.removeEventListener('pointerup', handleUp);
    };
    window.addEventListener('pointermove', handleMove);
    window.addEventListener('pointerup', handleUp);
  };

  const handleKeyDown = (e) => {
    if (!isInteractive) return;
    const step = e.shiftKey ? 5 : 1;
    switch (e.key) {
      case 'ArrowRight':
      case 'ArrowUp':
        e.preventDefault();
        commitValue(clampedValue + step);
        break;
      case 'ArrowLeft':
      case 'ArrowDown':
        e.preventDefault();
        commitValue(clampedValue - step);
        break;
      case 'Home':
        e.preventDefault();
        commitValue(min);
        break;
      case 'End':
        e.preventDefault();
        commitValue(max);
        break;
      default:
        break;
    }
  };

  const isLight = surface === 'light';
  const labelColor = isLight ? 'text-slate-700' : 'text-slate-200';
  const subLabelColor = isLight ? 'text-slate-400' : 'text-ink-muted';
  const pillClass = isLight
    ? 'bg-violet-50 text-violet-700 border-violet-200'
    : 'bg-violet-500/20 text-violet-200 border-violet-400/40';

  return (
    <div className="w-full select-none">
      {/* Top Endpoint Labels + Standard Value Pill */}
      <div className="flex items-center justify-between gap-3 mb-3">
        <span className={`text-sm font-semibold ${labelColor}`}>{leftLabel}</span>
        {!compact && (
          <span
            data-testid="spectrum-value-pill"
            className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-bold border ${pillClass}`}
          >
            {clampedValue} / {max}
          </span>
        )}
        <span className={`text-sm font-semibold text-right ${labelColor}`}>
          {rightLabel}
        </span>
      </div>

      {/* Interactive Gradient Track */}
      <div className={`relative ${compact ? 'pt-2 pb-8' : 'py-4'}`}>
        <div
          ref={trackRef}
          role="slider"
          tabIndex={isInteractive ? 0 : -1}
          aria-label={`${leftLabel} vers ${rightLabel}`}
          aria-valuemin={min}
          aria-valuemax={max}
          aria-valuenow={clampedValue}
          aria-readonly={!isInteractive}
          onKeyDown={handleKeyDown}
          onPointerDown={handlePointerDown}
          className={`relative h-3.5 w-full rounded-full spectrum-track-gradient shadow-inner touch-none ${
            isInteractive
              ? 'cursor-pointer focus:outline-none focus:ring-2 focus:ring-violet-glow focus:ring-offset-2 focus:ring-offset-midnight'
              : 'cursor-default opacity-90'
          }`}
        >
          {/* Visible Midpoint Tick */}
          <div
            aria-hidden="true"
            title={`Milieu (${midpoint})`}
            className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-0.5 h-6 bg-white/75 rounded-full pointer-events-none"
          />

          {/* White Round Thumb */}
          <div
            aria-hidden="true"
            style={{ left: `${percentage}%` }}
            className={`absolute top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-white shadow-lg border-2 border-violet-500 transition-[left] duration-75 pointer-events-none ${
              compact ? 'w-5 h-5' : 'w-6 h-6 ring-4 ring-violet-500/25'
            }`}
          />

          {/* Compact Value Badge Underneath Thumb */}
          {compact && (
            <div
              data-testid="spectrum-value-pill"
              style={{ left: `${percentage}%` }}
              className={`absolute top-6 -translate-x-1/2 px-2 py-0.5 rounded-full text-[11px] font-bold border whitespace-nowrap pointer-events-none ${pillClass}`}
            >
              {clampedValue} / {max}
            </div>
          )}
        </div>

        {/* Scale Boundary Indicators */}
        <div className={`flex justify-between text-[11px] mt-2 ${subLabelColor}`}>
          <span>{min}</span>
          <span>Milieu ({midpoint})</span>
          <span>{max}</span>
        </div>
      </div>

      {/* Optional Explanation Input */}
      {showExplanation && (
        <div className="mt-4">
          <div className="flex items-center justify-between mb-1.5">
            <label
              htmlFor="bipolar-explanation"
              className={`text-xs font-medium ${labelColor}`}
            >
              Pourquoi ce choix ? (optionnel)
            </label>
            <span className={`text-[11px] ${subLabelColor}`}>
              {(explanation || '').length}/{MAX_EXPLANATION_LENGTH}
            </span>
          </div>
          <textarea
            id="bipolar-explanation"
            rows={3}
            maxLength={MAX_EXPLANATION_LENGTH}
            disabled={!isInteractive}
            value={explanation || ''}
            onChange={(e) => onExplanationChange?.(e.target.value)}
            placeholder="Partagez brièvement l'argument qui motive votre position..."
            className={`w-full rounded-xl border px-3.5 py-2.5 text-sm transition-colors focus:outline-none focus:ring-2 ${
              isLight
                ? 'bg-slate-50 text-slate-900 border-slate-300 placeholder:text-slate-400 focus:border-violet-600 focus:ring-violet-500/30'
                : 'bg-midnight-deep/80 text-white border-border-subtle placeholder:text-ink-subtle focus:border-violet-glow focus:ring-violet-glow/30'
            }`}
          />
        </div>
      )}
    </div>
  );
}
