import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertTriangle, BookOpen, CheckCircle, Mic, Volume2, XCircle } from 'lucide-react'
import { LocalVoiceTest } from '../components/LocalVoiceTest'
import { Badge } from '../components/Badge'
import { clsx } from 'clsx'
import type { RetrieveResultItem } from '../types'

type Disposition = 'QUALIFIED' | 'NOT_QUALIFIED' | 'ESCALATED' | null

interface TranscriptLine {
    id: string
    speaker: 'Agent' | 'You'
    text: string
    ts: string
    kbContext?: string
}

function KBContextItem({ result }: { result: RetrieveResultItem }) {
    return <div className="rounded-lg border border-slate-700 bg-slate-800 p-3">
        <div className="mb-1 flex items-center justify-between">
            <span className="truncate text-xs font-medium text-white">{result.citation.title}</span>
            <span className={clsx('ml-2 shrink-0 text-xs font-bold', result.score >= 0.75 ? 'text-emerald-400' : result.score >= 0.5 ? 'text-amber-400' : 'text-slate-500')}>{(result.score * 100).toFixed(0)}%</span>
        </div>
        {result.citation.category && <Badge variant="gray">{result.citation.category}</Badge>}
        <p className="mt-2 line-clamp-2 text-xs text-slate-400">{result.content}</p>
    </div>
}

export default function VoiceAgent() {
    const [transcript, setTranscript] = useState<TranscriptLine[]>([])
    const [kbResults, setKbResults] = useState<RetrieveResultItem[]>([])
    const [disposition, setDisposition] = useState<Disposition>(null)
    const transcriptRef = useRef<HTMLDivElement>(null)

    useEffect(() => {
        transcriptRef.current?.scrollTo({ top: transcriptRef.current.scrollHeight, behavior: 'smooth' })
    }, [transcript])

    useEffect(() => {
        const last = [...transcript].reverse().find(line => line.speaker === 'Agent')
        if (!last) return
        const text = last.text.toLowerCase()
        if (text.includes('great fit') || text.includes('qualified') || text.includes('advisor will reach')) setDisposition('QUALIFIED')
        else if (text.includes('not eligible') || text.includes("don't qualify")) setDisposition('NOT_QUALIFIED')
        else if (text.includes('transfer') || text.includes('specialist advisor') || text.includes('senior agent')) setDisposition('ESCALATED')
    }, [transcript])

    const addTranscriptLine = useCallback((line: TranscriptLine) => {
        setTranscript(previous => [...previous, line])
    }, [])

    return <div className="mx-auto max-w-6xl p-6">
        <div className="mb-6 flex items-center justify-between">
            <div>
                <h1 className="mb-1 flex items-center gap-2 text-xl font-bold text-white"><Mic size={20} className="text-emerald-400" /> Voice Agent — Local Test</h1>
                <p className="text-sm text-slate-400">Health insurance qualification · local Whisper · Ollama · KB-grounded</p>
            </div>
            <div className="flex items-center gap-2 text-xs text-emerald-400"><CheckCircle size={14} /> Hey, Welcome</div>
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
            <div className="space-y-5 lg:col-span-2">
                <LocalVoiceTest onTranscriptLine={addTranscriptLine} onKbResults={setKbResults} />

                {disposition && <div className={clsx('flex items-center gap-3 rounded-xl border px-5 py-3', disposition === 'QUALIFIED' ? 'border-emerald-700 bg-emerald-950/40' : disposition === 'NOT_QUALIFIED' ? 'border-red-800 bg-red-950/40' : 'border-amber-700 bg-amber-950/30')}>
                    {disposition === 'QUALIFIED' && <CheckCircle size={16} className="text-emerald-400" />}
                    {disposition === 'NOT_QUALIFIED' && <XCircle size={16} className="text-red-400" />}
                    {disposition === 'ESCALATED' && <AlertTriangle size={16} className="text-amber-400" />}
                    <span className="text-sm font-semibold text-white">Disposition detected: {disposition}</span>
                </div>}

                {transcript.length > 0 && <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
                    <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3"><span className="text-xs font-medium text-slate-400">Conversation transcript</span><span className="text-xs text-slate-600">{transcript.length} turns</span></div>
                    <div ref={transcriptRef} className="max-h-72 space-y-3 overflow-y-auto p-4">
                        {transcript.map(line => <div key={line.id} className={clsx('flex gap-2', line.speaker === 'Agent' ? 'justify-start' : 'justify-end')}>
                            <div className={clsx('max-w-[80%] rounded-xl border px-3.5 py-2.5 text-xs leading-relaxed', line.speaker === 'Agent' ? 'border-blue-800 bg-blue-900/40 text-blue-100' : 'border-slate-700 bg-slate-800 text-slate-200')}><span className={clsx('mr-1 font-semibold', line.speaker === 'Agent' ? 'text-blue-400' : 'text-slate-400')}>{line.speaker}:</span>{line.text}</div>
                            <span className="self-end text-xs text-slate-700">{line.ts}</span>
                        </div>)}
                    </div>
                </div>}
            </div>

            <div className="space-y-4">
                <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
                    <div className="flex items-center gap-2 border-b border-slate-800 px-4 py-3"><BookOpen size={13} className="text-blue-400" /><span className="text-xs font-medium text-slate-400">KB Context</span></div>
                    <div className="min-h-32 space-y-2 p-3">{kbResults.length ? kbResults.map(result => <KBContextItem key={result.chunk_id} result={result} />) : <p className="pt-8 text-center text-xs text-slate-700">Retrieved source documents will appear after the agent replies.</p>}</div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
                    <p className="mb-3 text-xs font-medium text-slate-400">How it works</p>
                    <div className="space-y-2 text-xs text-slate-400"><p>1. Record one message.</p><p>2. Review and edit Whisper&apos;s transcript.</p><p>3. Send your approved text to Ollama.</p><p>4. Hear the browser voice response.</p></div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
                    <p className="mb-2 flex items-center gap-2 text-xs font-medium text-slate-400"><Volume2 size={13} /> Local services</p>
                    <p className="text-xs text-slate-600">Keep Ollama and <code className="text-slate-400">local_test_server.py</code> running while testing.</p>
                </div>
            </div>
        </div>
    </div>
}
