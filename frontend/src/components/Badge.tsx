import { clsx } from 'clsx'

type Variant = 'green' | 'red' | 'yellow' | 'blue' | 'purple' | 'gray'

const styles: Record<Variant, string> = {
    green: 'bg-emerald-900/60 text-emerald-300 border border-emerald-700',
    red: 'bg-red-900/60 text-red-300 border border-red-700',
    yellow: 'bg-amber-900/60 text-amber-300 border border-amber-700',
    blue: 'bg-blue-900/60 text-blue-300 border border-blue-700',
    purple: 'bg-violet-900/60 text-violet-300 border border-violet-700',
    gray: 'bg-slate-800 text-slate-400 border border-slate-700',
}

export function Badge({ children, variant = 'gray' }: { children: React.ReactNode; variant?: Variant }) {
    return (
        <span className={clsx('inline-flex items-center px-2 py-0.5 rounded text-xs font-medium', styles[variant])}>
            {children}
        </span>
    )
}
