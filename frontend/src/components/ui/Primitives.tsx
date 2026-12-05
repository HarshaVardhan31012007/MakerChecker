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
  default: 'bg-surface border-hairline-strong text-ink hover:bg-[var(--surface-hover)]',
  primary: 'bg-accent border-accent text-white hover:bg-accent-hover',
  success: 'bg-[#156d44] border-[#156d44] text-white hover:brightness-105',
  danger: 'bg-[#b82828] border-[#b82828] text-white hover:brightness-105',
  ghost: 'bg-transparent border-transparent text-ink-secondary hover:bg-[var(--surface-hover)] hover:text-ink',
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'h-[28px] px-2.5 text-[12px] rounded-xs',
  md: 'h-[32px] px-3.5 text-[12.5px] rounded-sm',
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

/**
 * Quiet typographic status indicator without colored background boxes.
 */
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
  const dotColor: Record<BadgeTone, string | null> = {
    pass: 'var(--pass)',
    exc: 'var(--exc)',
    warn: 'var(--text-muted)',
    info: 'var(--primary)',
    neutral: null,
  };

  const textColor: Record<BadgeTone, string> = {
    pass: 'text-ink',
    exc: 'text-[var(--exc-fg)]',
    warn: 'text-ink-secondary',
    info: 'text-ink-secondary',
    neutral: 'text-ink-muted',
  };

  return (
    <span
      title={title}
      className={cn(
        'inline-flex items-center gap-1.5 text-[12px] font-medium whitespace-nowrap',
        textColor[tone],
        className,
      )}
    >
      {dotColor[tone] && (
        <span
          className="w-1.5 h-1.5 rounded-full shrink-0"
          style={{ background: dotColor[tone] as string }}
          aria-hidden="true"
        />
      )}
      {children}
    </span>
  );
}

export function VerdictBadge({ verdict }: { verdict?: string | null }) {
  if (verdict === 'PASS') return <Badge tone="pass">Pass</Badge>;
  if (verdict === 'EXCEPTION') return <Badge tone="exc">Exception</Badge>;
  return <Badge tone="warn">{verdict || 'Incomplete'}</Badge>;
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
  return <Badge tone="neutral">{s}</Badge>;
}
