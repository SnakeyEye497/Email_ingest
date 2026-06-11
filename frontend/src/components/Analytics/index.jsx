import { useState, useEffect, useMemo } from 'react'
import { BarChart3, TrendingUp, TrendingDown, Mail, Clock, AlertTriangle, Filter } from 'lucide-react'
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { getSentimentTrend, getCategoryBreakdown, getThreads } from '../../api/client'

function sentimentColor(sentiment) {
  if (!sentiment) return 'bg-gray-500/20 text-gray-400'
  const s = sentiment.toLowerCase()
  if (s === 'positive' || s === 'very positive') return 'bg-emerald-500/20 text-emerald-400'
  if (s === 'negative' || s === 'very negative') return 'bg-red-500/20 text-red-400'
  if (s === 'neutral') return 'bg-blue-500/20 text-blue-400'
  if (s === 'mixed') return 'bg-yellow-500/20 text-yellow-400'
  return 'bg-gray-500/20 text-gray-400'
}

export default function Analytics() {
  const [senderFilter, setSenderFilter] = useState('')
  const [sentimentData, setSentimentData] = useState([])
  const [categoryData, setCategoryData] = useState([])
  const [allThreads, setAllThreads] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const fetchAll = async () => {
    setLoading(true)
    setError(null)
    try {
      const [threadsRes, categories] = await Promise.all([
        getThreads(''),
        getCategoryBreakdown().catch(() => []),
      ])
      const threads = Array.isArray(threadsRes) ? threadsRes : threadsRes?.threads || []
      setAllThreads(threads)
      setCategoryData(Array.isArray(categories) ? categories : [])
    } catch (err) {
      setError(err.message || 'Failed to load analytics')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchAll()
  }, [])

  useEffect(() => {
    if (!senderFilter.trim()) {
      setSentimentData([])
      return
    }
    getSentimentTrend(senderFilter.trim())
      .then((data) => setSentimentData(Array.isArray(data) ? data : []))
      .catch(() => setSentimentData([]))
  }, [senderFilter])

  const stats = useMemo(() => {
    const total = allThreads.length
    const open = allThreads.filter((t) => {
      const s = (t.status || '').toLowerCase()
      return s === 'open' || s === 'new' || s === 'in_progress'
    }).length
    const critical = allThreads.filter((t) => {
      const u = (t.urgency || '').toLowerCase()
      return u === 'high' || u === 'critical'
    }).length
    const sentiments = allThreads
      .map((t) => t.sentiment || t.analysis?.sentiment)
      .filter(Boolean)
    let avgSentiment = 0
    if (sentiments.length > 0) {
      const values = sentiments.map((s) => {
        const v = s.toLowerCase()
        if (v === 'very positive') return 1
        if (v === 'positive') return 0.5
        if (v === 'neutral') return 0
        if (v === 'negative') return -0.5
        if (v === 'very negative') return -1
        return 0
      })
      avgSentiment = values.reduce((a, b) => a + b, 0) / values.length
    }
    return { total, open, critical, avgSentiment: (avgSentiment * 100).toFixed(0) }
  }, [allThreads])

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-8 h-8 border-2 border-purple-500/30 border-t-purple-400 rounded-full animate-spin" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-gray-400">
        <AlertTriangle className="w-12 h-12 text-red-400 mb-4" />
        <p className="text-lg font-medium mb-2">Failed to load analytics</p>
        <p className="text-sm text-gray-500 mb-4">{error}</p>
        <button onClick={fetchAll} className="px-4 py-2 bg-purple-600 hover:bg-purple-500 rounded-lg text-sm font-medium transition-colors">
          Retry
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Analytics Dashboard</h2>
        <p className="text-sm text-gray-400 mt-1">Email intelligence metrics and trends</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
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
        <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-4">
          <div className="flex items-center gap-3">
            {Number(stats.avgSentiment) >= 0 ? (
              <TrendingUp className="w-5 h-5 text-emerald-400" />
            ) : (
              <TrendingDown className="w-5 h-5 text-red-400" />
            )}
            <span className="text-sm text-gray-400">Avg Sentiment</span>
          </div>
          <p className="text-2xl font-bold text-white mt-2">{stats.avgSentiment}%</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-medium text-gray-400 uppercase tracking-wider">Sentiment Trend</h3>
            <div className="flex items-center gap-2">
              <Filter className="w-3.5 h-3.5 text-gray-500" />
              <input
                type="text"
                placeholder="Filter by sender email..."
                value={senderFilter}
                onChange={(e) => setSenderFilter(e.target.value)}
                className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-gray-200 placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-purple-500/50 w-48"
              />
            </div>
          </div>
          {sentimentData.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={sentimentData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                  <XAxis dataKey="date" stroke="#6b7280" tick={{ fontSize: 11 }} />
                  <YAxis stroke="#6b7280" tick={{ fontSize: 11 }} domain={[-1, 1]} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#111827', border: '1px solid #1f2937', borderRadius: '8px', fontSize: '12px' }}
                    labelStyle={{ color: '#9ca3af' }}
                  />
                  <Legend />
                  <Line type="monotone" dataKey="sentiment" stroke="#a855f7" strokeWidth={2} name="Sentiment" dot={{ fill: '#a855f7', r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex items-center justify-center h-64 text-gray-500">
              <div className="text-center">
                <TrendingUp className="w-10 h-10 mx-auto mb-2 text-gray-600" />
                <p className="text-sm">Enter a sender email to view trend</p>
              </div>
            </div>
          )}
        </div>

        <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-6">
          <h3 className="text-sm font-medium text-gray-400 uppercase tracking-wider mb-4">Category Breakdown</h3>
          {categoryData.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={categoryData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                  <XAxis dataKey="category" stroke="#6b7280" tick={{ fontSize: 11 }} />
                  <YAxis stroke="#6b7280" tick={{ fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#111827', border: '1px solid #1f2937', borderRadius: '8px', fontSize: '12px' }}
                    labelStyle={{ color: '#9ca3af' }}
                  />
                  <Legend />
                  <Bar dataKey="count" fill="#a855f7" radius={[4, 4, 0, 0]} name="Count" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex items-center justify-center h-64 text-gray-500">
              <div className="text-center">
                <BarChart3 className="w-10 h-10 mx-auto mb-2 text-gray-600" />
                <p className="text-sm">No category data available</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
