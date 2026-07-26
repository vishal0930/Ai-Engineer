import { useEffect, useState } from 'react'
import { kbHealth } from '../api/kb'
import { nudgeHealth } from '../api/nudge'
import { StatusDot } from '../components/StatusDot'
import { Database, Zap, Mic, Globe, ExternalLink } from 'lucide-react'

interface ServiceStatus {
    kb: boolean | null
    nudge: boolean | null
    activeCalls: number
}

export default function Overview() {
    const [status, setStatus] = useState<ServiceStatus>({ kb: null, nudge: null, activeCalls: 0 })

    useEffect(() => {
        const check = async () => {
            const [kb, nudge] = await Promise.allSettled([kbHealth(), nudgeHealth()])
            setStatus({
                kb: kb.status === 'fulfilled' && kb.value.status === 'ok',
                nudge: nudge.status === 'fulfilled',
                activeCalls: nudge.status === 'fulfilled' ? (nudge.value as { active_calls: number }).active_calls : 0,
            })
        }
        check()
        const t = setInterval(check, 10000)
        return () => clearInterval(t)
    }, [])

    const cards = [
        {
            icon: Database, color: 'from-blue-500 to-cyan-500',
            title: 'Knowledge Base', subtitle: 'RAG pipeline · ChromaDB · Ollama embeddings',
            stat: status.kb === null ? '…' : status.kb ? 'Online' : 'Offline',
            statOk: status.kb ?? false,
            href: '/kb',
        },
        {
            icon: Zap, color: 'from-amber-500 to-orange-500',
            title: 'Live Nudge Engine', subtitle: 'faster-whisper · Ollama LLM · WebSocket',
            stat: `${status.activeCalls} active call${status.activeCalls !== 1 ? 's' : ''}`,
            statOk: status.nudge ?? false,
            href: '/nudges',
        },
        {
            icon: Mic, color: 'from-emerald-500 to-green-500',
            title: 'Voice Agent Q1', subtitle: 'Health insurance · LiveKit · Ollama',
            stat: 'Configuration',
            statOk: true,
            href: '/voice',
        },
        {
            icon: Globe, color: 'from-violet-500 to-purple-500',
            title: 'Multilingual Bots Q3', subtitle: 'Philippines · Indonesia · Taglish / Bahasa',
            stat: '2 markets',
            statOk: true,
            href: '/multilang',
        },
    ]

    return (
        <div className="p-8 max-w-5xl mx-auto">
            {/* Header */}
            <div className="mb-10">
                <h1 className="text-2xl font-bold text-white mb-1">AI Assessment Dashboard</h1>
                <p className="text-slate-400 text-sm">Four integrated AI systems — fully local via Ollama + faster-whisper</p>
            </div>

            {/* Service cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-5 mb-10">
                {cards.map(({ icon: Icon, color, title, subtitle, stat, statOk, href }) => (
                    <a
                        key={title} href={href}
                        className="group block bg-slate-900 border border-slate-800 rounded-xl p-5 hover:border-slate-700 transition-colors"
                    >
                        <div className="flex items-start justify-between mb-4">
                            <div className={`w-10 h-10 rounded-xl bg-gradient-to-br ${color} flex items-center justify-center`}>
                                <Icon size={18} className="text-white" />
                            </div>
                            <ExternalLink size={14} className="text-slate-600 group-hover:text-slate-400 transition-colors mt-1" />
                        </div>
                        <h3 className="font-semibold text-white text-sm mb-1">{title}</h3>
                        <p className="text-xs text-slate-500 mb-3">{subtitle}</p>
                        <StatusDot ok={statOk} label={stat} />
                    </a>
                ))}
            </div>

            {/* Architecture summary */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-6">
                <h2 className="text-sm font-semibold text-white mb-4">Local Stack</h2>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-center">
                    {[
                        { label: 'LLM', value: 'llama3.2', sub: 'Ollama' },
                        { label: 'Embeddings', value: 'nomic-embed-text', sub: 'Ollama' },
                        { label: 'ASR', value: 'Whisper base', sub: 'faster-whisper' },
                        { label: 'Vector DB', value: 'ChromaDB', sub: 'local persist' },
                    ].map(({ label, value, sub }) => (
                        <div key={label} className="rounded-lg bg-slate-800 p-3 transition-all duration-200 hover:bg-blue-950/70 hover:ring-1 hover:ring-blue-700/70 hover:shadow-lg hover:shadow-blue-950/30">
                            <p className="mb-1 text-xs text-slate-500">{label}</p>
                            <p className="text-sm font-medium text-white">{value}</p>
                            <p className="text-xs text-slate-600">{sub}</p>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    )
}
