import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
    plugins: [react()],
    resolve: {
        alias: { '@': '/src' },
    },
    server: {
        port: 3000,
        proxy: {
            // Knowledge Base Retrieval API
            '/api/kb': {
                target: 'http://localhost:8000',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/api\/kb/, ''),
            },
            // Real-Time Nudge Engine REST endpoints
            '/api/nudge': {
                target: 'http://localhost:8080',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/api\/nudge/, ''),
            },
            // WebSocket for nudge stream
            '/ws': {
                target: 'ws://localhost:8080',
                ws: true,
                changeOrigin: true,
            },
            // LiveKit token server
            '/api/token': {
                target: 'http://localhost:7880',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/api\/token/, ''),
            },
            // No-key local Whisper + Ollama test server
            '/api/local-voice': {
                target: 'http://localhost:7890',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/api\/local-voice/, ''),
            },
        },
    },
})
