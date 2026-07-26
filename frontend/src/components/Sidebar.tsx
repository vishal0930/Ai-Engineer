import { NavLink } from 'react-router-dom'
import { Database, Zap, Mic, Globe, LayoutDashboard } from 'lucide-react'
import { clsx } from 'clsx'

const NAV = [
    { to: '/', icon: LayoutDashboard, label: 'Overview' },
    { to: '/kb', icon: Database, label: 'Knowledge Base' },
    { to: '/nudges', icon: Zap, label: 'Live Nudges' },
    { to: '/voice', icon: Mic, label: 'Voice Agent' },
    { to: '/multilang', icon: Globe, label: 'Multilingual' },
]

export function Sidebar() {
    return (
        <aside className="w-56 shrink-0 flex flex-col bg-slate-900 border-r border-slate-800 min-h-screen">
            {/* Logo */}
            <div className="px-5 py-5 border-b border-slate-800">
                <div className="flex items-center gap-2">
                    <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 flex items-center justify-center">
                        <Zap size={14} className="text-white" />
                    </div>
                    <span className="font-semibold text-sm text-white">AI Assessment</span>
                </div>
            </div>

            {/* Nav */}
            <nav className="flex-1 px-3 py-4 space-y-1">
                {NAV.map(({ to, icon: Icon, label }) => (
                    <NavLink
                        key={to} to={to} end={to === '/'}
                        className={({ isActive }) =>
                            clsx(
                                'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors',
                                isActive
                                    ? 'bg-blue-600/20 text-blue-400 font-medium'
                                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
                            )
                        }
                    >
                        <Icon size={16} />
                        {label}
                    </NavLink>
                ))}
            </nav>

            <div className="px-5 py-4 border-t border-slate-800 text-xs text-slate-600">
                v1.0.0 · Ollama local
            </div>
        </aside>
    )
}
