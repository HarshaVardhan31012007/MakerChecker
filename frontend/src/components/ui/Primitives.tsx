import React from 'react';
import { cn } from '../../utils/cn';

type ButtonVariant = 'default' | 'primary' | 'success' | 'danger' | 'ghost';
type ButtonSize = 'sm' | 'md';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  busy?: boolean;
  busyLabel?: string;
}

const variantClasses: Record<ButtonVariant, string> = {
  default: 'bg-surface border-hairline-strong text-ink hover:bg-recessed',
  primary: 'bg-accent border-accent text-white hover:bg-accent-hover',
  success: 'bg-[#156d44] border-[#156d44] text-white hover:brightness-105',
  danger: 'bg-[#b82828] border-[#b82828] text-white hover:brightness-105',
  ghost: 'bg-transparent border-transparent text-ink-secondary hover:bg-recessed',
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'h-[26px] px-2.5 text-[12px] rounded-xs',
  md: 'h-[30px] px-3 text-[12.5px] rounded-sm',
};

export function Button({
  variant = 'default',
  size = 'md',
  busy = false,
  busyLabel,
  className,
  disabled,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type="button"
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      className={cn(
        'inline-flex items-center justify-center gap-1.5 border font-medium whitespace-nowrap cursor-pointer transition-colors disabled:opacity-45 disabled:cursor-not-allowed',
        variantClasses[variant],
        sizeClasses[size],
        className,
      )}
      {...props}
    >
      {busy ? (
        <>
          <span
            className="inline-block w-3 h-3 border-2 border-current border-r-transparent rounded-full animate-spin"
            aria-hidden="true"
          />
          <span>{busyLabel || children}</span>
        </>
      ) : (
        children
      )}
    </button>
  );
}

type BadgeTone = 'pass' | 'exc' | 'warn' | 'info' | 'neutral';

export function Badge({
  tone = 'neutral',
  className,
  children,
  title,
}: {
  tone?: BadgeTone;
  className?: string;
  children: React.ReactNode;
  title?: string;
}) {
  const styles: Record<BadgeTone, React.CSSProperties> = {
    pass: { background: 'var(--pass-bg)', color: 'var(--pass-fg)', borderColor: 'var(--pass-bd)' },
    exc: { background: 'var(--exc-bg)', color: 'var(--exc-fg)', borderColor: 'var(--exc-bd)' },
    warn: { background: 'var(--warn-bg)', color: 'var(--warn-fg)', borderColor: 'var(--warn-bd)' },
    info: { background: 'var(--info-bg)', color: 'var(--info-fg)', borderColor: 'var(--info-bd)' },
    neutral: { background: 'var(--surface-alt)', color: 'var(--text-secondary)', borderColor: 'var(--border)' },
  };

  return (
    <span
      title={title}
      style={styles[tone]}
      className={cn(
        'inline-flex items-center gap-1.5 h-5 px-2 border rounded-xs text-[11px] font-semibold tracking-wide whitespace-nowrap',
        className,
      )}
    >
      {children}
    </span>
  );
}

export function VerdictBadge({ verdict }: { verdict?: string | null }) {
  if (verdict === 'PASS') return <Badge tone="pass">PASS</Badge>;
  if (verdict === 'EXCEPTION') return <Badge tone="exc">EXCEPTION</Badge>;
  return <Badge tone="warn">{verdict || 'INCOMPLETE'}</Badge>;
}

export function StatusBadge({ status }: { status?: string | null }) {
  const s = status || 'Unknown';
  if (s === 'Approved' || s === 'published' || s === 'ruleset_published') {
    return <Badge tone="pass">{s}</Badge>;
  }
  if (s === 'Investigate' || s === 'rejected' || s === 'rule_rejected') {
    return <Badge tone="exc">{s}</Badge>;
  }
  if (s === 'Pending' || s === 'pending' || s === 'UNAPPROVED RULESET') {
    return <Badge tone="info">{s}</Badge>;
  }
  return <Badge tone="warn">{s}</Badge>;
}
