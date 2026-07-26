import { clsx } from 'clsx'

export function StatusDot({ ok, label }: { ok: boolean; label: string }) {
    return (
        <span className="inline-flex items-center gap-1.5 text-xs">
            <span className={clsx('w-2 h-2 rounded-full', ok ? 'bg-emerald-400 shadow-[0_0_6px_#34d399]' : 'bg-red-500')} />
            <span className={ok ? 'text-emerald-400' : 'text-red-400'}>{label}</span>
        </span>
    )
}
