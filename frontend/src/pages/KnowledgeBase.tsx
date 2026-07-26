import { useState, useRef } from 'react'
import { kbRetrieve, kbHealth } from '../api/kb'
import type { RetrieveResultItem } from '../types'
import { Search, Loader2, ExternalLink, BookOpen, AlertCircle } from 'lucide-react'
import { Badge } from '../components/Badge'
import { clsx } from 'clsx'

const CATEGORY_PRESETS = [
    'What health insurance plans do you offer?',
    'Are pre-existing conditions covered?',
    'How do I file a claim?',
    'What is the grace period for missed payments?',
    'When should I escalate to a human agent?',
]

function scoreColor(score: number) {
    if (score >= 0.75) return 'text-emerald-400'
    if (score >= 0.55) return 'text-amber-400'
    return 'text-red-400'
}

function sourceVariant(source: string): 'blue' | 'purple' | 'green' {
    if (source === 'pdf') return 'purple'
    if (source === 'docx') return 'green'
    return 'blue'
}

export default function KnowledgeBase() {
    const [query, setQuery] = useState('')
    const [topK, setTopK] = useState(5)
    const [hybrid, setHybrid] = useState(true)
    const [results, setResults] = useState<RetrieveResultItem[]>([])
    const [latency, setLatency] = useState<number | null>(null)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [health, setHealth] = useState<'ok' | 'error' | null>(null)
    const inputRef = useRef<HTMLInputElement>(null)

    const search = async (q: string = query) => {
        if (!q.trim()) return
        setLoading(true)
        setError(null)
        try {
            const data = await kbRetrieve(q, topK, hybrid)
            setResults(data.results)
            setLatency(data.latency_ms)
        } catch (e) {
            setError(String(e))
        } finally {
            setLoading(false)
        }
    }

    const checkHealth = async () => {
        try {
            const h = await kbHealth()
            setHealth(h.status === 'ok' ? 'ok' : 'error')
        } catch {
            setHealth('error')
        }
    }

    return (
        <div className="p-8 max-w-4xl mx-auto">
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1 className="text-xl font-bold text-white mb-1 flex items-center gap-2">
                        <BookOpen size={20} className="text-blue-400" />
                        Knowledge Base
                    </h1>
                    <p className="text-slate-400 text-sm">Semantic + hybrid BM25 retrieval · Ollama embeddings · ChromaDB</p>
                </div>
                <button
                    onClick={checkHealth}
                    className="text-xs px-3 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-slate-300 hover:bg-slate-700 transition"
                >
                    {health === null ? 'Check Health' : health === 'ok' ? '✅ Online' : '❌ Offline'}
                </button>
            </div>

            {/* Search bar */}
            <div className="mb-6 rounded-xl border border-slate-700 bg-slate-900 p-5 transition-all duration-200 hover:border-blue-700 hover:bg-blue-950/20 hover:shadow-lg hover:shadow-blue-950/20">
                <div className="flex gap-3 mb-4">
                    <div className="flex-1 relative">
                        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                        <input
                            ref={inputRef}
                            value={query}
                            onChange={(e) => setQuery(e.target.value)}
                            onKeyDown={(e) => e.key === 'Enter' && search()}
                            placeholder="Ask a question about insurance or finance…"
                            className="w-full pl-9 pr-4 py-2.5 bg-slate-800 border border-slate-700 rounded-lg text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500"
                        />
                    </div>
                    <button
                        onClick={() => search()}
                        disabled={loading || !query.trim()}
                        className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white text-sm rounded-lg font-medium transition flex items-center gap-2"
                    >
                        {loading ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}
                        Search
                    </button>
                </div>

                {/* Controls */}
                <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400">
                    <label className="flex items-center gap-2">
                        <span>Top K</span>
                        <select
                            value={topK}
                            onChange={(e) => setTopK(Number(e.target.value))}
                            className="bg-slate-800 border border-slate-700 rounded px-2 py-1 text-slate-300 focus:outline-none"
                        >
                            {[3, 5, 8, 10].map((n) => <option key={n} value={n}>{n}</option>)}
                        </select>
                    </label>
                    <label className="flex items-center gap-2 cursor-pointer">
                        <div
                            onClick={() => setHybrid(h => !h)}
                            className={clsx(
                                'w-8 h-4 rounded-full transition-colors relative cursor-pointer',
                                hybrid ? 'bg-blue-600' : 'bg-slate-700'
                            )}
                        >
                            <span className={clsx('absolute top-0.5 w-3 h-3 bg-white rounded-full transition-transform',
                                hybrid ? 'translate-x-4' : 'translate-x-0.5')} />
                        </div>
                        Hybrid BM25
                    </label>
                    {latency !== null && (
                        <span className="ml-auto text-slate-500">{latency.toFixed(1)} ms</span>
                    )}
                </div>

                {/* Presets */}
                <div className="mt-4 flex flex-wrap gap-2">
                    {CATEGORY_PRESETS.map((q) => (
                        <button
                            key={q}
                            onClick={() => { setQuery(q); search(q) }}
                            className="text-xs px-2.5 py-1 rounded-full bg-slate-800 border border-slate-700 text-slate-400 hover:text-white hover:border-slate-500 transition"
                        >
                            {q}
                        </button>
                    ))}
                </div>
            </div>

            {/* Error */}
            {error && (
                <div className="flex items-center gap-2 text-red-400 text-sm mb-4 bg-red-900/20 border border-red-800 rounded-lg p-3">
                    <AlertCircle size={14} /> {error}
                </div>
            )}

            {/* Results */}
            {results.length > 0 && (
                <div className="space-y-4">
                    <p className="text-xs text-slate-500">{results.length} results</p>
                    {results.map((r, i) => (
                        <div key={r.chunk_id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 hover:border-slate-700 transition">
                            <div className="flex items-start justify-between gap-3 mb-3">
                                <div className="flex items-center gap-2 flex-wrap">
                                    <span className="text-xs font-mono text-slate-600">#{i + 1}</span>
                                    <Badge variant={sourceVariant(r.citation.source)}>{r.citation.source.toUpperCase()}</Badge>
                                    {r.citation.category && (
                                        <Badge variant="gray">{r.citation.category}</Badge>
                                    )}
                                </div>
                                <span className={clsx('text-sm font-bold tabular-nums shrink-0', scoreColor(r.score))}>
                                    {(r.score * 100).toFixed(1)}%
                                </span>
                            </div>

                            <h3 className="text-sm font-semibold text-white mb-2">{r.citation.title}</h3>
                            <p className="text-xs text-slate-400 leading-relaxed mb-3 line-clamp-4">{r.content}</p>

                            <div className="flex items-center gap-3 text-xs text-slate-600">
                                {r.citation.url && (
                                    <a href={r.citation.url} target="_blank" rel="noopener noreferrer"
                                        className="flex items-center gap-1 hover:text-slate-400 transition">
                                        <ExternalLink size={11} /> {r.citation.url.replace(/^https?:\/\//, '').slice(0, 50)}
                                    </a>
                                )}
                                {r.citation.page && <span>Page {r.citation.page}</span>}
                                <span className="ml-auto">{r.chunk_id.slice(0, 12)}…</span>
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {!loading && results.length === 0 && query && !error && (
                <div className="text-center text-slate-600 py-16 text-sm">No results found. Try a different query.</div>
            )}
            {!query && results.length === 0 && (
                <div className="text-center text-slate-700 py-16 text-sm">Enter a query above or click a preset to search the knowledge base.</div>
            )}
        </div>
    )
}
