import { useState, useEffect, useMemo } from 'react'
import { Search, Mail, AlertTriangle, TrendingUp, TrendingDown, Clock, RefreshCw } from 'lucide-react'
import { getThreads } from '../../api/client'
import useEmailStream from '../../hooks/useEmailStream'

function sentimentColor(sentiment) {
  if (!sentiment) return 'bg-gray-500/20 text-gray-400'
  const s = sentiment.toLowerCase()
  if (s === 'positive' || s === 'very positive') return 'bg-emerald-500/20 text-emerald-400'
  if (s === 'negative' || s === 'very negative') return 'bg-red-500/20 text-red-400'
  if (s === 'neutral') return 'bg-blue-500/20 text-blue-400'
  if (s === 'mixed') return 'bg-yellow-500/20 text-yellow-400'
  return 'bg-gray-500/20 text-gray-400'
}

function urgencyColor(urgency) {
  if (!urgency) return 'bg-gray-500/20 text-gray-400'
  const u = urgency.toLowerCase()
  if (u === 'high' || u === 'critical') return 'bg-red-500/20 text-red-400 ring-1 ring-red-500/30'
  if (u === 'medium') return 'bg-yellow-500/20 text-yellow-400'
  if (u === 'low') return 'bg-green-500/20 text-green-400'
  return 'bg-gray-500/20 text-gray-400'
}

function statusColor(status) {
  if (!status) return 'bg-gray-500/20 text-gray-400'
  const s = status.toLowerCase()
  if (s === 'open' || s === 'new') return 'bg-blue-500/20 text-blue-400'
  if (s === 'in_progress' || s === 'in progress') return 'bg-purple-500/20 text-purple-400'
  if (s === 'resolved' || s === 'closed') return 'bg-emerald-500/20 text-emerald-400'
  if (s === 'ignored') return 'bg-gray-500/20 text-gray-400'
  return 'bg-gray-500/20 text-gray-400'
}

export default function MissionControl({ onSelectEmail }) {
  const [threads, setThreads] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState('')
  const { events, connected } = useEmailStream()

  const fetchThreads = async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await getThreads('')
      setThreads(Array.isArray(data) ? data : data?.threads || [])
    } catch (err) {
      setError(err.message || 'Failed to load threads')
      setThreads([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchThreads()
  }, [])

  useEffect(() => {
    if (events.length > 0) {
      fetchThreads()
    }
  }, [events.length])

  const filtered = useMemo(() => {
    if (!search.trim()) return threads
    const q = search.toLowerCase()
    return threads.filter((t) => {
      const sender = (t.sender_email || t.sender || '').toLowerCase()
      const subject = (t.subject || '').toLowerCase()
      const category = (t.category || '').toLowerCase()
      return sender.includes(q) || subject.includes(q) || category.includes(q)
    })
  }, [threads, search])

  const stats = useMemo(() => {
    const total = threads.length
    const open = threads.filter((t) => {
      const s = (t.status || '').toLowerCase()
      return s === 'open' || s === 'new' || s === 'in_progress'
    }).length
    const critical = threads.filter((t) => {
      const u = (t.urgency || '').toLowerCase()
      return u === 'high' || u === 'critical'
    }).length
    return { total, open, critical }
  }, [threads])

  const getSender = (t) => t.sender_email || t.sender || 'Unknown'
  const getSubject = (t) => t.subject || '(No Subject)'
  const getCategory = (t) => t.category || '-'
  const getUrgency = (t) => t.urgency || '-'
  const getSentiment = (t) => t.sentiment || t.analysis?.sentiment || '-'
  const getStatus = (t) => t.status || 'new'
  const getConfidence = (t) => {
    const c = t.confidence ?? t.analysis?.confidence
    return c != null ? `${(c * 100).toFixed(0)}%` : '-'
  }
  const getTimestamp = (t) => {
    const ts = t.timestamp || t.received_at || t.created_at
    if (!ts) return '-'
    try {
      return new Date(ts).toLocaleString()
    } catch {
      return ts
    }
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-gray-400">
        <AlertTriangle className="w-12 h-12 text-red-400 mb-4" />
        <p className="text-lg font-medium mb-2">Failed to load threads</p>
        <p className="text-sm text-gray-500 mb-4">{error}</p>
        <button onClick={fetchThreads} className="px-4 py-2 bg-purple-600 hover:bg-purple-500 rounded-lg text-sm font-medium transition-colors">
          Retry
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white">Mission Control</h2>
          <p className="text-sm text-gray-400 mt-1">Real-time email intelligence overview</p>
        </div>
        <div className="flex items-center gap-3">
          <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium ${connected ? 'bg-emerald-500/20 text-emerald-400' : 'bg-red-500/20 text-red-400'}`}>
            <span className={`w-2 h-2 rounded-full ${connected ? 'bg-emerald-400' : 'bg-red-400'}`} />
            {connected ? 'Live' : 'Disconnected'}
          </div>
          <button onClick={fetchThreads} className="p-2 hover:bg-gray-800 rounded-lg transition-colors" title="Refresh">
            <RefreshCw className={`w-4 h-4 text-gray-400 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-4">
          <div className="flex items-center gap-3">
            <Mail className="w-5 h-5 text-blue-400" />
            <span className="text-sm text-gray-400">Total Emails</span>
          </div>
          <p className="text-2xl font-bold text-white mt-2">{stats.total}</p>
        </div>
        <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-4">
          <div className="flex items-center gap-3">
            <Clock className="w-5 h-5 text-purple-400" />
            <span className="text-sm text-gray-400">Open Threads</span>
          </div>
          <p className="text-2xl font-bold text-white mt-2">{stats.open}</p>
        </div>
        <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-4">
          <div className="flex items-center gap-3">
            <AlertTriangle className="w-5 h-5 text-red-400" />
            <span className="text-sm text-gray-400">Critical Items</span>
          </div>
          <p className="text-2xl font-bold text-white mt-2">{stats.critical}</p>
        </div>
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500" />
        <input
          type="text"
          placeholder="Search by sender, subject, or category..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full bg-gray-900/60 border border-gray-800 rounded-xl pl-10 pr-4 py-3 text-sm text-gray-100 placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-purple-500/50 focus:border-purple-500/50 transition-all"
        />
      </div>

      {loading && threads.length === 0 ? (
        <div className="flex items-center justify-center py-20">
          <div className="w-8 h-8 border-2 border-purple-500/30 border-t-purple-400 rounded-full animate-spin" />
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-20 text-gray-500">
          <Search className="w-12 h-12 mb-4" />
          <p className="text-lg font-medium">No threads found</p>
          <p className="text-sm">{search ? 'Try a different search term' : 'No email threads available'}</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-gray-800">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-900/80 border-b border-gray-800">
                <th className="text-left px-4 py-3 font-medium text-gray-400">Sender</th>
                <th className="text-left px-4 py-3 font-medium text-gray-400">Subject</th>
                <th className="text-left px-4 py-3 font-medium text-gray-400">Category</th>
                <th className="text-left px-4 py-3 font-medium text-gray-400">Urgency</th>
                <th className="text-left px-4 py-3 font-medium text-gray-400">Sentiment</th>
                <th className="text-left px-4 py-3 font-medium text-gray-400">Status</th>
                <th className="text-left px-4 py-3 font-medium text-gray-400">Confidence</th>
                <th className="text-left px-4 py-3 font-medium text-gray-400">Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((t, i) => {
                const sentiment = getSentiment(t)
                const isNegative = sentiment.toLowerCase().includes('negative')
                return (
                  <tr
                    key={t.id || i}
                    onClick={() => onSelectEmail && onSelectEmail(getSender(t))}
                    className="border-b border-gray-800/50 hover:bg-gray-800/30 cursor-pointer transition-colors last:border-0"
                  >
                    <td className="px-4 py-3 font-medium text-gray-200">{getSender(t)}</td>
                    <td className="px-4 py-3 text-gray-300 max-w-[200px] truncate">{getSubject(t)}</td>
                    <td className="px-4 py-3">
                      <span className="px-2 py-0.5 rounded-md text-xs font-medium bg-gray-800 text-gray-300">
                        {getCategory(t)}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-md text-xs font-medium ${urgencyColor(getUrgency(t))}`}>
                        {getUrgency(t)}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs font-medium ${sentimentColor(sentiment)}`}>
                        {isNegative ? <TrendingDown className="w-3 h-3" /> : <TrendingUp className="w-3 h-3" />}
                        {sentiment}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-md text-xs font-medium ${statusColor(getStatus(t))}`}>
                        {getStatus(t).replace(/_/g, ' ')}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-400">{getConfidence(t)}</td>
                    <td className="px-4 py-3 text-gray-500 text-xs whitespace-nowrap">{getTimestamp(t)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
