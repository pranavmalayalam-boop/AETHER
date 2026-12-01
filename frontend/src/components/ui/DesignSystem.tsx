import { useEffect, type ButtonHTMLAttributes, type ReactNode } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  Info,
  Loader2,
  ShieldAlert,
  X,
} from 'lucide-react';

export function Card({
  title,
  subtitle,
  actions,
  children,
  className = '',
}: {
  title?: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-xl border border-slate-800 bg-[#0C1322] p-5 shadow-sm ${className}`}
    >
      {(title || actions) && (
        <header className="mb-4 flex flex-wrap items-start justify-between gap-3 border-b border-slate-800/80 pb-3">
          <div>
            {title && <h2 className="text-base font-semibold text-white">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function Button({
  variant = 'primary',
  loading = false,
  children,
  className = '',
  disabled,
  type = 'button',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
  loading?: boolean;
}) {
  const styles: Record<string, string> = {
    primary:
      'bg-amber-500 text-slate-950 hover:bg-amber-400 border border-amber-400/50 font-semibold',
    secondary: 'bg-slate-800 text-slate-100 hover:bg-slate-700 border border-slate-700 font-medium',
    danger: 'bg-rose-600/90 text-white hover:bg-rose-500 border border-rose-500/60 font-medium',
    ghost: 'bg-transparent text-slate-300 hover:bg-slate-800/80 border border-transparent',
  };

  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm transition focus-visible:outline-2 focus-visible:outline-amber-400 disabled:cursor-not-allowed disabled:opacity-50 ${styles[variant]} ${className}`}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
}

/**
 * Accessible status & severity badge. Never communicates state by color alone:
 * always renders a semantic icon + explicit uppercase label.
 */
export function StatusBadge({ value, label }: { value: string; label?: string }) {
  const normalized = value.toLowerCase();
  const display = (label || value).replaceAll('_', ' ').toUpperCase();

  if (['critical', 'destroyed', 'failed', 'flooded_impassable', 'error'].includes(normalized)) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-md border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 text-xs font-semibold text-rose-200">
        <ShieldAlert className="h-3.5 w-3.5 text-rose-400" aria-hidden="true" />
        <span>{display}</span>
      </span>
    );
  }
  if (
    ['high', 'severe', 'partially_blocked', 'damaged', 'strained', 'manual'].includes(normalized)
  ) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/40 bg-amber-500/15 px-2 py-0.5 text-xs font-semibold text-amber-200">
        <AlertTriangle className="h-3.5 w-3.5 text-amber-400" aria-hidden="true" />
        <span>{display}</span>
      </span>
    );
  }
  if (
    [
      'ok',
      'completed',
      'active',
      'accessible',
      'available',
      'verified_navic',
      'valid',
      'operational',
      'recommended_verified',
      'field_verified',
    ].includes(normalized)
  ) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-md border border-emerald-500/40 bg-emerald-500/15 px-2 py-0.5 text-xs font-semibold text-emerald-200">
        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
        <span>{display}</span>
      </span>
    );
  }
  if (['demo', 'demo_sample', 'demo_only'].includes(normalized)) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-md border border-sky-500/40 bg-sky-500/15 px-2 py-0.5 text-xs font-semibold text-sky-200">
        <FlaskConical className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
        <span>{display}</span>
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1.5 rounded-md border border-slate-600 bg-slate-800 px-2 py-0.5 text-xs font-medium text-slate-200">
      <Info className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
      <span>{display}</span>
    </span>
  );
}

export function LoadingState({ message = 'Loading operational data...' }: { message?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center justify-center gap-3 rounded-xl border border-slate-800 bg-[#0C1322] p-8 text-sm text-slate-300"
    >
      <Loader2 className="h-5 w-5 animate-spin text-amber-400" aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="rounded-xl border border-dashed border-slate-700 bg-[#0C1322]/60 p-8 text-center">
      <Info className="mx-auto mb-2 h-6 w-6 text-slate-400" aria-hidden="true" />
      <h3 className="text-sm font-semibold text-white">{title}</h3>
      <p className="mx-auto mt-1 max-w-md text-xs text-slate-400">{description}</p>
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-500/40 bg-rose-950/40 p-4 text-sm text-rose-100"
    >
      <div className="flex items-center gap-2">
        <AlertCircle className="h-5 w-5 shrink-0 text-rose-400" aria-hidden="true" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

export function SuccessBanner({ message, onDismiss }: { message: string; onDismiss?: () => void }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center justify-between gap-3 rounded-xl border border-emerald-500/40 bg-emerald-950/40 px-4 py-3 text-sm text-emerald-100"
    >
      <div className="flex items-center gap-2">
        <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
        <span>{message}</span>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="rounded p-1 text-emerald-200 hover:bg-emerald-900/50"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

export function AccessibleModal({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="aether-modal-title"
    >
      <div className="w-full max-w-lg rounded-xl border border-slate-700 bg-[#0C1322] p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between border-b border-slate-800 pb-3">
          <h2 id="aether-modal-title" className="text-base font-semibold text-white">
            {title}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
