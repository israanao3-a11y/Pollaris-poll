import { Loader2 } from 'lucide-react';

const VARIANTS = {
  primary:
    'polaris-glow-btn text-white border border-violet-soft/30 focus:ring-violet-glow',
  secondary:
    'bg-white/5 hover:bg-white/10 text-slate-100 border border-border-subtle focus:ring-violet-glow',
  ghost:
    'bg-transparent hover:bg-white/5 text-ink-muted hover:text-white border border-transparent focus:ring-violet-glow',
  danger:
    'bg-rose-600/80 hover:bg-rose-600 text-white border border-rose-400/30 focus:ring-rose-500',
  light:
    'bg-violet-600 hover:bg-violet-700 text-white border border-violet-500 shadow-sm focus:ring-violet-500',
};

const SIZES = {
  sm: 'px-3 py-1.5 text-xs rounded-lg',
  md: 'px-4 py-2.5 text-sm rounded-xl',
  lg: 'px-6 py-3 text-base rounded-xl',
};

export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled = false,
  className = '',
  type = 'button',
  ...rest
}) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 font-medium transition-all duration-150 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-midnight ${VARIANTS[variant] || VARIANTS.primary} ${SIZES[size] || SIZES.md} ${className}`}
      {...rest}
    >
      {loading && <Loader2 className="w-4 h-4 animate-spin" />}
      {children}
    </button>
  );
}
