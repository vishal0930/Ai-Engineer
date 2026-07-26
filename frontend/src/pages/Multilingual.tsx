import { useState } from 'react'
import { Globe, ChevronDown, ChevronUp, Mic2, MessageSquare } from 'lucide-react'
import { Badge } from '../components/Badge'
import { clsx } from 'clsx'
import type { RetrieveResultItem } from '../types'

type Market = 'ph' | 'id'

const MARKETS = {
    ph: {
        name: 'Philippines',
        flag: '🇵🇭',
        sector: 'Life Insurance / Bancassurance',
        bot: 'Maya',
        asr: 'Whisper-1 (tl + en)',
        tts: 'shimmer (OpenAI)',
        flow: 'Bancassurance cross-sell',
        codeSwitching: 'Taglish (intra-sentential)',
        languages: ['English', 'Filipino/Tagalog', 'Taglish'],
        accent: 'Metro Manila',
        terms: ['premium', 'polisya', 'benepisyaryo', 'rider', 'lapse ng polisya', 'saklaw ng insurance'],
        localization: [
            {
                title: 'Premium Inquiry',
                bad: '"The premium for this policy is 500 pesos per month."',
                good: '"Ang premium po nito ay limang daang piso lang bawat buwan — katumbas lang \'yan ng isang Jollibee meal deal araw-araw. Sulit na sulit po para sa proteksyon ng inyong pamilya."',
                reason: 'Jollibee anchors cost to a relatable daily expense. "Sulit" (worth it) is a culturally resonant value signal.',
            },
            {
                title: 'Beneficiary Nomination',
                bad: '"You may nominate a beneficiary for your policy."',
                good: '"Mahalaga po ang mag-nominate ng benepisyaryo — \'yun po ang taong matatanggap ng insurance money para sa inyong pamilya kapag may mangyari sa inyo."',
                reason: 'Frames beneficiary nomination through family protection. Uses "mangyari sa inyo" — a culturally softer phrase.',
            },
            {
                title: 'Lapse Reminder',
                bad: '"Your policy has lapsed due to non-payment."',
                good: '"Nakita po namin na may missed payment kayo last month — baka nakalimutan lang, nangyayari \'yan sa lahat. May 30-day grace period pa po kayo."',
                reason: 'Opens with understanding ("nakalimutan lang"). Pivots to solution immediately. No accusatory tone.',
            },
        ],
        transcripts: [
            { title: 'Cooperative (Taglish)', outcome: 'QUALIFIED', lang: 'Taglish', highlight: 'PHP 900/mo whole life, 1 beneficiary (spouse)' },
            { title: 'Objection + Escalation', outcome: 'ESCALATED', lang: 'Formal Tagalog', highlight: 'Escalation in Tagalog — no English switch' },
        ],
    },
    id: {
        name: 'Indonesia',
        flag: '🇮🇩',
        sector: 'Multifinance / Consumer Finance',
        bot: 'Dika',
        asr: 'Whisper-1 (id + en)',
        tts: 'onyx (OpenAI)',
        flow: 'Installment reminder & qualification',
        codeSwitching: 'Finance English loanwords',
        languages: ['Formal Bahasa', 'Colloquial Bahasa (Gaul)', 'Finance loanwords'],
        accent: 'Jakarta + Javanese regional',
        terms: ['cicilan', 'tenor', 'denda', 'DP', 'jatuh tempo', 'angsuran', 'pembiayaan'],
        localization: [
            {
                title: 'Installment Reminder — Register Matching',
                bad: '"You will be charged a penalty of 0.5% per day if you do not pay on time."',
                good: '[Formal] "Kami paham situasinya bisa sulit — apakah ada kendala? Kami mungkin bisa bantu carikan solusi."\n[Colloquial] "Mau ngingetin aja nih, cicilan lo bulan ini Rp 1.500.000 jatuh tempo tanggal 25."',
                reason: 'Empathy-first reduces call abandonment and aligns with OJK debt-collection tone guidelines.',
            },
            {
                title: 'DP and Tenor Calculation',
                bad: '"The down payment is 20% and installment is calculated at 1.2% flat per month."',
                good: '[Colloquial] "Motor itu harganya Rp 150 juta. DP-nya minimal 30 juta ya. Kalau tenor 36 bulan, cicilan lo sekitar 4,6 juta sebulan."',
                reason: 'DP, tenor, cicilan are natural loanwords — no translation needed. Colloquial version drops honorifics naturally.',
            },
            {
                title: 'Escalation — Register Preserved',
                bad: '"Please hold while I transfer you to a senior agent."',
                good: '[Colloquial] "Oke, gue transfer lo ke tim kita ya. Nggak perlu ngulang cerita — gue udah kasih catatan ke mereka."',
                reason: 'Escalation stays in caller\'s register (colloquial). No unexpected formal switch. Prior context preserved.',
            },
        ],
        transcripts: [
            { title: 'Formal Bahasa — Loan Qualification', outcome: 'QUALIFIED', lang: 'Formal Bahasa', highlight: 'Rp 25M motor, 48-month tenor' },
            { title: 'Colloquial + Javanese Accent', outcome: 'PAYMENT ARRANGED', lang: 'Colloquial / Javanese', highlight: 'Partial payment, WER ~11% on Javanese accent' },
        ],
    },
}

function LiveMultilingualTest({ market }: { market: Market }) {
    const samples = {
        ph: 'May coverage ba ang pre-existing conditions?',
        id: 'Apakah kondisi yang sudah ada sebelumnya ditanggung?',
    }
    const [input, setInput] = useState(samples[market])
    const [answer, setAnswer] = useState('')
    const [sources, setSources] = useState<RetrieveResultItem[]>([])
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')

    const submit = async () => {
        if (!input.trim()) return
        setLoading(true)
        setError('')
        try {
            const response = await fetch('/api/local-voice/multilingual-chat', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ market, text: input }),
            })
            const data = await response.json()
            if (!response.ok) throw new Error(data.detail || 'Multilingual reply failed')
            setAnswer(data.text)
            setSources(Array.isArray(data.kb_results) ? data.kb_results : [])
        } catch (err) {
            setError(err instanceof Error ? err.message : String(err))
        } finally { setLoading(false) }
    }

    return <div className="rounded-xl border border-violet-800 bg-violet-950/20 p-5">
        <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-violet-300"><MessageSquare size={16} /> Live multilingual RAG test</div>
        <p className="mb-3 text-xs text-slate-400">Enter a customer question in {MARKETS[market].languages.slice(0, 2).join(' or ')}. The bot retrieves business context, then replies in the customer&apos;s language.</p>
        <textarea value={input} onChange={event => setInput(event.target.value)} rows={3} className="w-full resize-y rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white focus:border-violet-500 focus:outline-none" />
        <div className="mt-3 flex gap-2">
            <button onClick={() => setInput(samples[market])} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300">Use sample</button>
            <button onClick={submit} disabled={loading || !input.trim()} className="rounded-lg bg-violet-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50">{loading ? 'Retrieving…' : 'Send to bot'}</button>
        </div>
        {error && <p className="mt-3 text-xs text-red-400">{error}</p>}
        {answer && <div className="mt-4 rounded-lg border border-slate-700 bg-slate-900 p-3"><p className="mb-1 text-xs font-medium text-violet-300">{MARKETS[market].bot}</p><p className="text-sm leading-relaxed text-slate-200">{answer}</p></div>}
        {sources.length > 0 && <div className="mt-3"><p className="mb-1 text-xs text-slate-500">Retrieved business sources</p>{sources.slice(0, 2).map(source => <p key={source.chunk_id} className="text-xs text-slate-300">• {source.citation.title}</p>)}</div>}
    </div>
}

function MarketPanel({ market }: { market: typeof MARKETS['ph'] }) {
    const [locOpen, setLocOpen] = useState<number | null>(null)

    return (
        <div className="space-y-5">
            {/* Config */}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {[
                    { label: 'Bot Name', value: market.bot },
                    { label: 'ASR', value: market.asr },
                    { label: 'TTS', value: market.tts },
                    { label: 'Flow', value: market.flow },
                    { label: 'Code-switching', value: market.codeSwitching },
                    { label: 'Accent tested', value: market.accent },
                ].map(({ label, value }) => (
                    <div key={label} className="bg-slate-800 rounded-lg px-3 py-2.5">
                        <p className="text-xs text-slate-500 mb-0.5">{label}</p>
                        <p className="text-xs font-medium text-white">{value}</p>
                    </div>
                ))}
            </div>

            {/* Finance terms */}
            <div>
                <p className="text-xs text-slate-500 mb-2">Natural finance terms used</p>
                <div className="flex flex-wrap gap-2">
                    {market.terms.map(t => (
                        <code key={t} className="text-xs bg-slate-800 border border-slate-700 text-violet-300 px-2 py-0.5 rounded">{t}</code>
                    ))}
                </div>
            </div>

            {/* Localization examples */}
            <div>
                <p className="text-xs text-slate-500 mb-3">Localization examples (adaptation, not translation)</p>
                <div className="space-y-2">
                    {market.localization.map((ex, i) => (
                        <div key={i} className="bg-slate-800 border border-slate-700 rounded-xl overflow-hidden">
                            <button
                                onClick={() => setLocOpen(locOpen === i ? null : i)}
                                className="w-full flex items-center justify-between px-4 py-3 hover:bg-slate-700/50 transition text-left"
                            >
                                <span className="text-sm font-medium text-white">{i + 1}. {ex.title}</span>
                                {locOpen === i ? <ChevronUp size={13} className="text-slate-500" /> : <ChevronDown size={13} className="text-slate-500" />}
                            </button>
                            {locOpen === i && (
                                <div className="px-4 pb-4 space-y-3 border-t border-slate-700">
                                    <div>
                                        <p className="text-xs text-red-400 mb-1">❌ Literal translation (don't do this)</p>
                                        <p className="text-xs text-slate-400 italic">{ex.bad}</p>
                                    </div>
                                    <div>
                                        <p className="text-xs text-emerald-400 mb-1">✅ Localized</p>
                                        <p className="text-xs text-slate-200 whitespace-pre-line">{ex.good}</p>
                                    </div>
                                    <div className="bg-slate-900 rounded-lg p-2.5">
                                        <p className="text-xs text-slate-500">💡 {ex.reason}</p>
                                    </div>
                                </div>
                            )}
                        </div>
                    ))}
                </div>
            </div>

            {/* Transcripts */}
            <div>
                <p className="text-xs text-slate-500 mb-3">Test call transcripts</p>
                <div className="space-y-2">
                    {market.transcripts.map(t => (
                        <div key={t.title} className="bg-slate-800 border border-slate-700 rounded-lg px-4 py-3 flex items-center justify-between gap-3">
                            <div>
                                <p className="text-sm font-medium text-white mb-1">{t.title}</p>
                                <p className="text-xs text-slate-500">{t.highlight}</p>
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                                <Badge variant="gray">{t.lang}</Badge>
                                <Badge variant={t.outcome === 'QUALIFIED' || t.outcome === 'PAYMENT ARRANGED' ? 'green' : 'yellow'}>
                                    {t.outcome}
                                </Badge>
                            </div>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    )
}

export default function Multilingual() {
    const [activeMarket, setActiveMarket] = useState<Market>('ph')
    const market = MARKETS[activeMarket]

    return (
        <div className="p-8 max-w-4xl mx-auto">
            <div className="mb-8">
                <h1 className="text-xl font-bold text-white mb-1 flex items-center gap-2">
                    <Globe size={20} className="text-violet-400" />
                    Multilingual Bots — Q3
                </h1>
                <p className="text-slate-400 text-sm">Native-language voice bots · Philippines + Indonesia · Code-switching + regional accents</p>
            </div>

            {/* Market tabs */}
            <div className="flex gap-2 mb-6">
                {(Object.keys(MARKETS) as Market[]).map(m => (
                    <button
                        key={m}
                        onClick={() => setActiveMarket(m)}
                        className={clsx(
                            'flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-medium border transition',
                            activeMarket === m
                                ? 'bg-violet-600/20 border-violet-600 text-violet-300'
                                : 'bg-slate-800 border-slate-700 text-slate-400 hover:text-white'
                        )}
                    >
                        <span className="text-base">{MARKETS[m].flag}</span>
                        {MARKETS[m].name}
                    </button>
                ))}
            </div>

            {/* Market header */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 mb-6">
                <div className="flex items-center gap-3 mb-1">
                    <span className="text-2xl">{market.flag}</span>
                    <div>
                        <h2 className="text-base font-bold text-white">{market.name}</h2>
                        <p className="text-xs text-slate-400">{market.sector}</p>
                    </div>
                </div>
                <div className="flex flex-wrap gap-2 mt-3">
                    {market.languages.map(l => <Badge key={l} variant="purple">{l}</Badge>)}
                </div>
            </div>

            <div className="mb-6"><LiveMultilingualTest key={activeMarket} market={activeMarket} /></div>

            <MarketPanel market={market} />
        </div>
    )
}
