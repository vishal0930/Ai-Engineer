import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { Sidebar } from './components/Sidebar'
import Overview from './pages/Overview'
import KnowledgeBase from './pages/KnowledgeBase'
import LiveNudges from './pages/LiveNudges'
import VoiceAgent from './pages/VoiceAgent'
import Multilingual from './pages/Multilingual'

export default function App() {
    return (
        <BrowserRouter>
            <div className="flex min-h-screen">
                <Sidebar />
                <main className="flex-1 overflow-y-auto bg-slate-950">
                    <Routes>
                        <Route path="/" element={<Overview />} />
                        <Route path="/kb" element={<KnowledgeBase />} />
                        <Route path="/nudges" element={<LiveNudges />} />
                        <Route path="/voice" element={<VoiceAgent />} />
                        <Route path="/multilang" element={<Multilingual />} />
                    </Routes>
                </main>
            </div>
        </BrowserRouter>
    )
}
