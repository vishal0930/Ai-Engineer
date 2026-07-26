import { useRef, useState } from 'react'
import { Mic, Square, Volume2 } from 'lucide-react'
import type { RetrieveResultItem } from '../types'

type TranscriptLine = { id: string; speaker: 'Agent' | 'You'; text: string; ts: string }
type ConversationMessage = { role: 'user' | 'assistant'; content: string }

export function LocalVoiceTest({ onTranscriptLine, onKbResults }: {
    onTranscriptLine: (line: TranscriptLine) => void
    onKbResults: (results: RetrieveResultItem[]) => void
}) {
    const [recording, setRecording] = useState(false)
    const [working, setWorking] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [draft, setDraft] = useState('')
    const [history, setHistory] = useState<ConversationMessage[]>([])
    const recorder = useRef<MediaRecorder | null>(null)
    const chunks = useRef<Blob[]>([])
    const addLine = (speaker: TranscriptLine['speaker'], text: string) => onTranscriptLine({ id: crypto.randomUUID(), speaker, text, ts: new Date().toLocaleTimeString() })
    const speak = (text: string) => {
        window.speechSynthesis.cancel()
        window.speechSynthesis.speak(new SpeechSynthesisUtterance(text))
    }

    const startRecording = async () => {
        setError(null)
        if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
            setError('Use current Chrome or Edge on localhost to record from your microphone.')
            return
        }
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
            const nextRecorder = new MediaRecorder(stream)
            chunks.current = []
            nextRecorder.ondataavailable = event => { if (event.data.size) chunks.current.push(event.data) }
            nextRecorder.onstop = async () => {
                stream.getTracks().forEach(track => track.stop())
                setRecording(false)
                setWorking(true)
                try {
                    const blob = new Blob(chunks.current, { type: nextRecorder.mimeType || 'audio/webm' })
                    const transcriptResponse = await fetch('/api/local-voice/transcribe', { method: 'POST', body: blob, headers: { 'Content-Type': blob.type } })
                    const transcriptData = await transcriptResponse.json()
                    if (!transcriptResponse.ok) throw new Error(transcriptData.detail || 'Transcription failed')
                    setDraft(transcriptData.text)
                } catch (err) {
                    setError(err instanceof Error ? err.message : String(err))
                } finally {
                    setWorking(false)
                }
            }
            recorder.current = nextRecorder
            nextRecorder.start()
            setRecording(true)
        } catch (err) {
            setError(err instanceof Error ? err.message : 'Microphone access was denied.')
        }
    }

    const sendDraft = async () => {
        const text = draft.trim()
        if (!text) return
        setError(null)
        setWorking(true)
        try {
            addLine('You', text)
            setDraft('')
            const chatResponse = await fetch('/api/local-voice/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, history }) })
            const chatData = await chatResponse.json()
            if (!chatResponse.ok) throw new Error(chatData.detail || 'Ollama response failed')
            addLine('Agent', chatData.text)
            setHistory(previous => [...previous, { role: 'user' as const, content: text }, { role: 'assistant' as const, content: chatData.text }].slice(-12))
            onKbResults(Array.isArray(chatData.kb_results) ? chatData.kb_results : [])
            speak(chatData.text)
        } catch (err) {
            setDraft(text)
            setError(err instanceof Error ? err.message : String(err))
        } finally {
            setWorking(false)
        }
    }

    return <div className="bg-slate-900 border border-emerald-800 rounded-xl p-5 space-y-3">
        <div className="flex items-center gap-2 text-emerald-400 text-sm font-semibold"><Volume2 size={16} /> Local no-key test mode</div>
        <p className="text-xs text-slate-400">Record one turn, review and edit the local Whisper transcript, then send it to Ollama. Replies use your computer&apos;s voice.</p>
        <button onClick={recording ? () => recorder.current?.stop() : startRecording} disabled={working} className="flex items-center gap-2 px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-sm font-semibold rounded-lg transition">
            {recording ? <><Square size={15} /> Stop &amp; send</> : <><Mic size={15} /> {working ? 'Processing…' : 'Hold a test conversation'}</>}
        </button>
        {recording && <p className="text-xs text-red-400 animate-pulse">Recording… speak, then click Stop &amp; send.</p>}
        {draft && <div className="space-y-2">
            <label className="block text-xs font-medium text-slate-300">Review transcript before sending</label>
            <textarea value={draft} onChange={event => setDraft(event.target.value)} disabled={working} rows={4} className="w-full resize-y rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white focus:border-emerald-500 focus:outline-none disabled:opacity-50" />
            <div className="flex gap-2">
                <button onClick={sendDraft} disabled={working || !draft.trim()} className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50">{working ? 'Sending…' : 'Send to Aria'}</button>
                <button onClick={() => setDraft('')} disabled={working} className="rounded-lg border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-300 transition hover:bg-slate-800 disabled:opacity-50">Discard</button>
            </div>
        </div>}
        {error && <p className="text-xs text-red-400">{error}</p>}
    </div>
}
