import { useEffect, useRef, useState, useCallback } from 'react'
import { openNudgeSocket } from '../api/nudge'
import type { Nudge, CallSummary } from '../types'

export function useNudgeSocket() {
    const [nudges, setNudges] = useState<Nudge[]>([])
    const [summary, setSummary] = useState<CallSummary | null>(null)
    const [connected, setConnected] = useState(false)
    const wsRef = useRef<WebSocket | null>(null)

    const connect = useCallback(() => {
        if (wsRef.current?.readyState === WebSocket.OPEN) return
        const ws = openNudgeSocket(
            (data) => {
                const d = data as unknown as { type?: string } & Record<string, unknown>
                if (d.type === 'call_summary') {
                    setSummary(d as unknown as CallSummary)
                } else {
                    const nudge = d as unknown as Nudge
                    setNudges((prev) => {
                        const exists = prev.some((n) => n.id === nudge.id)
                        if (exists) return prev
                        return [nudge, ...prev].slice(0, 100)
                    })
                }
            },
            () => {
                setConnected(false)
                setTimeout(connect, 3000)
            }
        )
        ws.onopen = () => setConnected(true)
        wsRef.current = ws
    }, [])

    useEffect(() => {
        connect()
        return () => wsRef.current?.close()
    }, [connect])

    const clearNudges = () => {
        setNudges([])
        setSummary(null)
    }

    const loadNudges = (items: Nudge[]) => {
        setNudges(items)
    }

    return { nudges, summary, connected, clearNudges, loadNudges }
}
