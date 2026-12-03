export default function Card({
  children,
  className = '',
  padding = 'p-6',
  hover = false,
  ...rest
}) {
  return (
    <div
      className={`glass-card rounded-2xl ${padding} ${
        hover ? 'transition-all duration-200 hover:border-violet-glow/40 hover:-translate-y-0.5' : ''
      } ${className}`}
      {...rest}
    >
      {children}
    </div>
  );
}
