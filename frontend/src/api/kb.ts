import type { HealthResponse, RetrieveResponse } from '../types'

const BASE = '/api/kb'

export async function kbHealth(): Promise<HealthResponse> {
    const res = await fetch(`${BASE}/health`)
    return res.json()
}

export async function kbRetrieve(
    query: string,
    topK = 5,
    hybrid = true,
    filters?: Record<string, string>
): Promise<RetrieveResponse> {
    const res = await fetch(`${BASE}/retrieve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query, top_k: topK, hybrid, filters }),
    })
    if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error(err?.detail ?? `HTTP ${res.status}`)
    }
    return res.json()
}
