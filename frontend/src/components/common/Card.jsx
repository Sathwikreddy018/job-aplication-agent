import { classNames } from '@/utils/helpers';

export function Card({ children, className = '', ...rest }) {
  return (
    <div
      className={classNames(
        'rounded-xl border border-border bg-card text-card-foreground shadow-sm',
        className
      )}
      {...rest}
    >
      {children}
    </div>
  );
}

export function CardHeader({ children, className = '' }) {
  return (
    <div className={classNames('flex flex-col space-y-1.5 p-6', className)}>
      {children}
    </div>
  );
}

export function CardTitle({ children, className = '' }) {
  return (
    <h3 className={classNames('text-lg font-semibold leading-none tracking-tight', className)}>
      {children}
    </h3>
  );
}

export function CardDescription({ children, className = '' }) {
  return (
    <p className={classNames('text-sm text-muted-foreground', className)}>
      {children}
    </p>
  );
}

export function CardContent({ children, className = '' }) {
  return <div className={classNames('p-6 pt-0', className)}>{children}</div>;
}

export function CardFooter({ children, className = '' }) {
  return (
    <div className={classNames('flex items-center p-6 pt-0', className)}>
      {children}
    </div>
  );
}
