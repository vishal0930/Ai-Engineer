// ── Knowledge Base ──────────────────────────────────────────────────────────
export interface Citation {
    record_id: string
    title: string
    source: 'web' | 'pdf' | 'docx'
    url: string | null
    page: number | null
    category: string | null
    retrieved_at: string
}

export interface RetrieveResultItem {
    chunk_id: string
    score: number
    content: string
    citation: Citation
}

export interface RetrieveResponse {
    results: RetrieveResultItem[]
    total: number
    query: string
    latency_ms: number
    retrieved_at: string
}

export interface HealthResponse {
    status: 'ok' | 'unavailable'
    reason?: string
}

// ── Nudge Engine ─────────────────────────────────────────────────────────────
export type SignalType =
    | 'compliance_gap'
    | 'sentiment_negative'
    | 'buying_signal'
    | 'missed_opportunity'
    | 'intent_shift'

export type NudgePriority = 'high' | 'medium' | 'low'

export interface Nudge {
    id: string
    type: SignalType
    message: string
    confidence: number
    priority: NudgePriority
    source_span: string
    expires_at: number
    created_at: string
    metadata: Record<string, unknown>
    reviewer_label?: string
    expired?: boolean
}

export interface CallSummary {
    type: 'call_summary'
    call_id: string
    duration_seconds: number
    p50_latency_ms: number
    p95_latency_ms: number
    total_nudges_emitted: number
    total_nudges_suppressed: number
    signal_type_counts: Record<string, number>
    ended_at: string
}

export interface NudgesResponse {
    call_id: string
    nudges: Nudge[]
}
