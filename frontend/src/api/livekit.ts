export interface TokenResponse {
    token: string
    identity: string
    room: string
    expires_in: number
}

export async function fetchRoomToken(
    room: string,
    identity?: string,
    useCase = 'voice_agent'
): Promise<TokenResponse> {
    const res = await fetch('/api/token/token', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ room, identity, use_case: useCase }),
    })
    if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error(err?.detail ?? `Token request failed: HTTP ${res.status}`)
    }
    return res.json()
}

export async function tokenServerHealth(): Promise<{ status: string; livekit_configured: boolean }> {
    const res = await fetch('/api/token/health')
    return res.json()
}
