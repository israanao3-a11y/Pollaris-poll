const KPI_STYLES = {
  violet: {
    card: 'from-violet-600/25 via-indigo-900/30 to-midnight-card/90 border-violet-500/30',
    iconBg: 'bg-violet-500/25 text-violet-300 border-violet-400/30',
  },
  blue: {
    card: 'from-blue-600/25 via-indigo-900/30 to-midnight-card/90 border-blue-500/30',
    iconBg: 'bg-blue-500/25 text-blue-300 border-blue-400/30',
  },
  green: {
    card: 'from-emerald-600/25 via-teal-900/25 to-midnight-card/90 border-emerald-500/30',
    iconBg: 'bg-emerald-500/25 text-emerald-300 border-emerald-400/30',
  },
  orange: {
    card: 'from-amber-500/25 via-orange-900/25 to-midnight-card/90 border-amber-500/30',
    iconBg: 'bg-amber-500/25 text-amber-300 border-amber-400/30',
  },
};

export default function KpiCard({
  label,
  value,
  icon: Icon,
  gradient = 'violet',
  subtitle,
}) {
  const style = KPI_STYLES[gradient] || KPI_STYLES.violet;

  return (
    <div
      className={`rounded-2xl border bg-gradient-to-br ${style.card} p-5 shadow-lg backdrop-blur-md`}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-ink-muted">
            {label}
          </p>
          <p className="mt-2 text-3xl font-bold text-white tracking-tight">
            {value}
          </p>
          {subtitle && (
            <p className="mt-1 text-xs text-ink-muted">{subtitle}</p>
          )}
        </div>
        {Icon && (
          <div
            className={`w-11 h-11 rounded-xl border flex items-center justify-center shrink-0 ${style.iconBg}`}
          >
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
    </div>
  );
}
