import { useState } from 'react'
import { Inbox, MessageSquare, BarChart3 } from 'lucide-react'
import MissionControl from './components/MissionControl'
import ThreadWorkspace from './components/ThreadWorkspace'
import Analytics from './components/Analytics'

const tabs = [
  { id: 'mission-control', label: 'Mission Control', icon: Inbox },
  { id: 'thread-workspace', label: 'Thread Workspace', icon: MessageSquare },
  { id: 'analytics', label: 'Analytics Dashboard', icon: BarChart3 },
]

export default function App() {
  const [activeTab, setActiveTab] = useState('mission-control')
  const [selectedEmail, setSelectedEmail] = useState(null)

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100 flex flex-col">
      <header className="border-b border-gray-800 bg-gray-900/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-purple-500 to-indigo-600 flex items-center justify-center">
                <span className="text-white font-bold text-sm">S</span>
              </div>
              <h1 className="text-xl font-semibold text-white">SenAI CRM</h1>
            </div>
            <nav className="flex items-center gap-1">
              {tabs.map((tab) => {
                const Icon = tab.icon
                const isActive = activeTab === tab.id
                return (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
                      isActive
                        ? 'bg-purple-600/20 text-purple-300 border border-purple-500/30 shadow-lg shadow-purple-500/10'
                        : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800/50 border border-transparent'
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                    {tab.label}
                  </button>
                )
              })}
            </nav>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 w-full">
        {activeTab === 'mission-control' && (
          <MissionControl onSelectEmail={setSelectedEmail} />
        )}
        {activeTab === 'thread-workspace' && (
          <ThreadWorkspace
            emailId={selectedEmail}
            onBack={() => { setActiveTab('mission-control'); setSelectedEmail(null) }}
            onSelectEmail={setSelectedEmail}
          />
        )}
        {activeTab === 'analytics' && <Analytics />}
      </main>
    </div>
  )
}
