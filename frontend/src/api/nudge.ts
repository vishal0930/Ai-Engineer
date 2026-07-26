import type { NudgesResponse, CallSummary } from '../types'

const BASE = '/api/nudge'

export async function getNudges(callId: string, activeOnly = false): Promise<NudgesResponse> {
    const res = await fetch(`${BASE}/nudges/${callId}?active_only=${activeOnly}`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return res.json()
}

export async function getCallSummary(callId: string): Promise<CallSummary> {
    const res = await fetch(`${BASE}/summary/${callId}`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return res.json()
}

export async function nudgeHealth(): Promise<{ status: string; active_calls: number }> {
    const res = await fetch(`${BASE}/health`)
    return res.json()
}

/** Open a WebSocket subscription to /ws/nudges for live push */
export function openNudgeSocket(
    onMessage: (data: unknown) => void,
    onClose?: () => void
): WebSocket {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${proto}://${location.host}/ws/nudges`)
    ws.onmessage = (e) => {
        try { onMessage(JSON.parse(e.data)) } catch { /* ignore */ }
    }
    ws.onclose = () => onClose?.()
    return ws
}
