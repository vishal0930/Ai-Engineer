import { useState } from 'react'
import { useNudgeSocket } from '../hooks/useNudgeSocket'
import { getCallSummary, getNudges } from '../api/nudge'
import type { Nudge, CallSummary, NudgePriority, SignalType } from '../types'
import { Zap, Trash2, RefreshCw, ChevronDown, ChevronUp } from 'lucide-react'
import { Badge } from '../components/Badge'
import { StatusDot } from '../components/StatusDot'
import { clsx } from 'clsx'

const PRIORITY_STYLES: Record<NudgePriority, string> = {
    high: 'border-l-red-500 bg-red-950/30',
    medium: 'border-l-amber-500 bg-amber-950/20',
    low: 'border-l-blue-500 bg-blue-950/20',
}

const TYPE_BADGE: Record<SignalType, { label: string; variant: 'red' | 'yellow' | 'green' | 'blue' | 'purple' }> = {
    compliance_gap: { label: 'Compliance Gap', variant: 'red' },
    sentiment_negative: { label: 'Frustration', variant: 'yellow' },
    buying_signal: { label: 'Buying Signal', variant: 'green' },
    missed_opportunity: { label: 'Missed Opp.', variant: 'blue' },
    intent_shift: { label: 'Intent Shift', variant: 'purple' },
}

function NudgeCard({ nudge }: { nudge: Nudge }) {
    const [expanded, setExpanded] = useState(false)
    const typeInfo = TYPE_BADGE[nudge.type] ?? { label: nudge.type, variant: 'gray' as const }
    const isExpired = Date.now() / 1000 > nudge.expires_at

    return (
        <div className={clsx(
            'border-l-4 rounded-r-xl p-4 transition-opacity',
            PRIORITY_STYLES[nudge.priority],
            isExpired && 'opacity-40'
        )}>
            <div className="flex items-start justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2 mb-2">
                    <Badge variant={typeInfo.variant}>{typeInfo.label}</Badge>
                    <Badge variant={nudge.priority === 'high' ? 'red' : nudge.priority === 'medium' ? 'yellow' : 'blue'}>
                        {nudge.priority.toUpperCase()}
                    </Badge>
                    <span className="text-xs text-slate-500">{(nudge.confidence * 100).toFixed(0)}% conf</span>
                    {isExpired && <Badge variant="gray">Expired</Badge>}
                </div>
                <button onClick={() => setExpanded(e => !e)} className="text-slate-600 hover:text-slate-400 shrink-0">
                    {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                </button>
            </div>

            <p className="text-sm text-slate-200 leading-snug mb-2">{nudge.message}</p>

            {nudge.source_span && (
                <p className="text-xs text-slate-500 italic line-clamp-1">"{nudge.source_span}"</p>
            )}

            {expanded && (
                <div className="mt-3 pt-3 border-t border-slate-700 space-y-1 text-xs text-slate-500">
                    <div>ID: <span className="font-mono text-slate-400">{nudge.id.slice(0, 16)}…</span></div>
                    <div>Speaker: <span className="text-slate-400">{String(nudge.metadata?.speaker ?? '—')}</span></div>
                    <div>ASR latency: <span className="text-slate-400">{String(nudge.metadata?.asr_latency_ms ?? '—')} ms</span></div>
                    <div>Signal latency: <span className="text-slate-400">{String(nudge.metadata?.signal_extraction_latency_ms ?? '—')} ms</span></div>
                    <div>Created: <span className="text-slate-400">{new Date(nudge.created_at).toLocaleTimeString()}</span></div>
                </div>
            )}
        </div>
    )
}

function SummaryPanel({ summary }: { summary: CallSummary }) {
    return (
        <div className="bg-slate-900 border border-slate-700 rounded-xl p-5 mb-6">
            <h3 className="text-sm font-semibold text-white mb-4">Call Summary — {summary.call_id}</h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                {[
                    { label: 'Duration', value: `${summary.duration_seconds}s` },
                    { label: 'P50 Latency', value: `${summary.p50_latency_ms} ms` },
                    { label: 'P95 Latency', value: `${summary.p95_latency_ms} ms` },
                    { label: 'Emitted', value: String(summary.total_nudges_emitted) },
                    { label: 'Suppressed', value: String(summary.total_nudges_suppressed) },
                    ...Object.entries(summary.signal_type_counts).map(([k, v]) => ({ label: k.replace('_', ' '), value: String(v) })),
                ].map(({ label, value }) => (
                    <div key={label} className="bg-slate-800 rounded-lg p-3 text-center">
                        <p className="text-xs text-slate-500 mb-0.5">{label}</p>
                        <p className="text-sm font-semibold text-white">{value}</p>
                    </div>
                ))}
            </div>
        </div>
    )
}

export default function LiveNudges() {
    const { nudges, summary, connected, clearNudges, loadNudges } = useNudgeSocket()
    const [callIdInput, setCallIdInput] = useState('')
    const [polledSummary, setPolledSummary] = useState<CallSummary | null>(null)
    const [filterType, setFilterType] = useState<string>('all')

    const fetchSummary = async () => {
        if (!callIdInput.trim()) return
        try {
            const callId = callIdInput.trim()
            const [s, nudgeResponse] = await Promise.all([
                getCallSummary(callId),
                getNudges(callId),
            ])
            setPolledSummary(s)
            loadNudges(nudgeResponse.nudges)
        } catch (e) {
            alert('Call not found: ' + String(e))
        }
    }

    const displayed = filterType === 'all' ? nudges : nudges.filter(n => n.type === filterType)
    const activeSummary = summary ?? polledSummary

    return (
        <div className="p-8 max-w-4xl mx-auto">
            {/* Header */}
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1 className="text-xl font-bold text-white mb-1 flex items-center gap-2">
                        <Zap size={20} className="text-amber-400" />
                        Live Nudge Dashboard
                    </h1>
                    <p className="text-slate-400 text-sm">Real-time agent recommendations · P50 &lt;3s · faster-whisper ASR</p>
                </div>
                <div className="flex items-center gap-3">
                    <StatusDot ok={connected} label={connected ? 'WS Connected' : 'Disconnected'} />
                    <button onClick={clearNudges} className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-slate-400 hover:text-white transition">
                        <Trash2 size={12} /> Clear
                    </button>
                </div>
            </div>

            {/* Stats strip */}
            <div className="grid grid-cols-4 gap-3 mb-6">
                {[
                    { label: 'Total Nudges', value: nudges.length },
                    { label: 'High Priority', value: nudges.filter(n => n.priority === 'high').length },
                    { label: 'Compliance Gaps', value: nudges.filter(n => n.type === 'compliance_gap').length },
                    { label: 'Buying Signals', value: nudges.filter(n => n.type === 'buying_signal').length },
                ].map(({ label, value }) => (
                    <div key={label} className="bg-slate-900 border border-slate-800 rounded-xl p-4 text-center">
                        <p className="text-2xl font-bold text-white">{value}</p>
                        <p className="text-xs text-slate-500 mt-1">{label}</p>
                    </div>
                ))}
            </div>

            {/* Poll by call ID */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 mb-6 flex gap-3">
                <input
                    value={callIdInput}
                    onChange={e => setCallIdInput(e.target.value)}
                    placeholder="Enter call_id to fetch summary…"
                    className="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-600 focus:outline-none focus:border-blue-500"
                />
                <button onClick={fetchSummary}
                    className="flex items-center gap-1.5 px-4 py-2 bg-slate-700 hover:bg-slate-600 rounded-lg text-sm text-white transition">
                    <RefreshCw size={13} /> Fetch
                </button>
            </div>

            {/* Summary panel */}
            {activeSummary && <SummaryPanel summary={activeSummary} />}

            {/* Filter tabs */}
            <div className="flex gap-2 mb-4 flex-wrap">
                {['all', 'compliance_gap', 'buying_signal', 'sentiment_negative', 'missed_opportunity', 'intent_shift'].map(t => (
                    <button
                        key={t}
                        onClick={() => setFilterType(t)}
                        className={clsx(
                            'text-xs px-3 py-1 rounded-full border transition',
                            filterType === t
                                ? 'bg-blue-600 border-blue-500 text-white'
                                : 'bg-slate-800 border-slate-700 text-slate-400 hover:text-white'
                        )}
                    >
                        {t === 'all' ? 'All' : t.replace('_', ' ')}
                    </button>
                ))}
            </div>

            {/* Nudge feed */}
            <div className="space-y-3">
                {displayed.length === 0 && (
                    <div className="text-center py-16 text-slate-600 text-sm">
                        {connected ? 'Waiting for nudges… Start a call simulation to see live nudges.' : 'WebSocket disconnected — retrying…'}
                    </div>
                )}
                {displayed.map(n => <NudgeCard key={n.id} nudge={n} />)}
            </div>
        </div>
    )
}
