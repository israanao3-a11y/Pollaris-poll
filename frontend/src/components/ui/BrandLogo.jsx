import polarisLogo from '../../assets/polaris-logo.svg';

export default function BrandLogo({ compact = false, size = 'md' }) {
  const iconDim = size === 'sm' ? 'w-7 h-7' : size === 'lg' ? 'w-10 h-10' : 'w-8 h-8';
  const textClass =
    size === 'sm'
      ? 'text-lg'
      : size === 'lg'
        ? 'text-2xl'
        : 'text-xl';

  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <img src={polarisLogo} alt="Logo POLARIS" className={`${iconDim} shrink-0`} />
      {!compact && (
        <span
          className={`${textClass} font-bold tracking-wider text-white`}
          style={{ fontFamily: 'var(--font-display)' }}
        >
          POLARIS
        </span>
      )}
    </div>
  );
}
