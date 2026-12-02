'use client';

import { useId, useState, type InputHTMLAttributes, type ReactNode } from 'react';
import { Eye, EyeOff, Loader2, AlertCircle, CheckCircle2, Info } from 'lucide-react';
import { cn } from '@/lib/utils';

export function AuthShell({ title, subtitle, children, footer }: {
  title: string;
  subtitle?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="bg-gradient-to-b from-[#F3F6FC] to-white min-h-[calc(100vh-4.5rem)] py-12 sm:py-16 px-4">
      <div className="max-w-md mx-auto">
        <div className="bg-white border border-gray-200 rounded-2xl shadow-sm p-6 sm:p-8">
          <h1 className="text-2xl text-[#162058] mb-1">{title}</h1>
          {subtitle && <p className="text-sm text-gray-500 mb-6 leading-relaxed">{subtitle}</p>}
          {children}
        </div>
        {footer && <div className="text-center text-sm text-gray-600 mt-6">{footer}</div>}
      </div>
    </div>
  );
}

type FieldProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  error?: string;
  hint?: string;
};

export function Field({ label, error, hint, className, type, ...props }: FieldProps) {
  const id = useId();
  const [show, setShow] = useState(false);
  const isPassword = type === 'password';
  return (
    <div className={className}>
      <label htmlFor={id} className="block text-sm font-semibold text-gray-700 mb-1.5">{label}</label>
      <div className="relative">
        <input
          id={id}
          type={isPassword && show ? 'text' : type}
          aria-invalid={!!error}
          aria-describedby={error ? `${id}-err` : hint ? `${id}-hint` : undefined}
          className={cn(
            'w-full rounded-xl border bg-white px-3.5 py-2.5 text-[15px] text-gray-900 placeholder:text-gray-400',
            'focus:outline-none focus:ring-2 focus:ring-[#4A72D4]/40 focus:border-[#2348A8] transition',
            error ? 'border-red-400' : 'border-gray-300',
            isPassword && 'pr-11',
          )}
          {...props}
        />
        {isPassword && (
          <button
            type="button"
            onClick={() => setShow((s) => !s)}
            className="absolute inset-y-0 right-0 px-3 text-gray-400 hover:text-gray-600"
            aria-label={show ? 'Sembunyikan password' : 'Tampilkan password'}
          >
            {show ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
          </button>
        )}
      </div>
      {error ? (
        <p id={`${id}-err`} className="text-xs text-red-600 mt-1.5">{error}</p>
      ) : hint ? (
        <p id={`${id}-hint`} className="text-xs text-gray-500 mt-1.5">{hint}</p>
      ) : null}
    </div>
  );
}

export function SubmitButton({ loading, children, className, ...props }: {
  loading?: boolean;
  children: ReactNode;
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="submit"
      disabled={loading || props.disabled}
      className={cn(
        'w-full flex items-center justify-center gap-2 bg-[#1B3A8C] hover:bg-[#162058] text-white font-semibold',
        'py-3 rounded-xl transition-colors disabled:opacity-60 disabled:cursor-not-allowed',
        className,
      )}
      {...props}
    >
      {loading && <Loader2 className="w-4 h-4 animate-spin" />}
      {children}
    </button>
  );
}

export function Alert({ tone = 'error', children }: { tone?: 'error' | 'success' | 'info'; children: ReactNode }) {
  const styles = {
    error: 'bg-red-50 border-red-200 text-red-700',
    success: 'bg-green-50 border-green-200 text-green-800',
    info: 'bg-blue-50 border-blue-200 text-[#162058]',
  }[tone];
  const Icon = tone === 'error' ? AlertCircle : tone === 'success' ? CheckCircle2 : Info;
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={cn('flex gap-2.5 border rounded-xl px-3.5 py-3 text-sm', styles)}>
      <Icon className="w-4 h-4 mt-0.5 shrink-0" />
      <div className="leading-relaxed">{children}</div>
    </div>
  );
}

export function OrDivider() {
  return (
    <div className="flex items-center gap-3 my-6 text-xs text-gray-400 uppercase tracking-wider">
      <span className="h-px flex-1 bg-gray-200" /> atau <span className="h-px flex-1 bg-gray-200" />
    </div>
  );
}

export function PageSpinner() {
  return (
    <div className="flex justify-center py-24">
      <Loader2 className="w-6 h-6 animate-spin text-[#1B3A8C]" />
    </div>
  );
}
