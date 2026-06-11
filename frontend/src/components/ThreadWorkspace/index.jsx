import { useState, useEffect } from 'react'
import { ArrowLeft, Play, Eye, Brain, Globe, AlertTriangle, RefreshCw, ChevronDown, ChevronRight, Loader2 } from 'lucide-react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import useThread from '../../hooks/useThread'
import { getSentimentTrend, getAgentReasoning, getReputation, runAgent, dryRunAgent } from '../../api/client'

function sentimentColor(sentiment) {
  if (!sentiment) return 'bg-gray-500/20 text-gray-400'
  const s = sentiment.toLowerCase()
  if (s === 'positive' || s === 'very positive') return 'bg-emerald-500/20 text-emerald-400'
  if (s === 'negative' || s === 'very negative') return 'bg-red-500/20 text-red-400'
  if (s === 'neutral') return 'bg-blue-500/20 text-blue-400'
  if (s === 'mixed') return 'bg-yellow-500/20 text-yellow-400'
  return 'bg-gray-500/20 text-gray-400'
}

export default function ThreadWorkspace({ emailId, onBack, onSelectEmail }) {
  const { thread, loading, error, refetch } = useThread(emailId)
  const [sentimentTrend, setSentimentTrend] = useState([])
  const [reasoning, setReasoning] = useState(null)
  const [reputation, setReputation] = useState(null)
  const [reasoningLoading, setReasoningLoading] = useState(false)
  const [agentRunning, setAgentRunning] = useState(false)
  const [expandedReasoning, setExpandedReasoning] = useState(false)
  const [actionError, setActionError] = useState(null)

  useEffect(() => {
    if (!emailId) return
    setSentimentTrend([])
    setReasoning(null)
    setReputation(null)
    setExpandedReasoning(false)
    setActionError(null)

    // emailId is actually the sender email address
    getSentimentTrend(emailId).then(setSentimentTrend).catch(() => {})
    getReputation(emailId).then(setReputation).catch(() => {})
  }, [emailId])

  const handleRunAgent = async () => {
    if (!emailId || agentRunning) return
    setAgentRunning(true)
    setActionError(null)
    try {
      await runAgent(emailId)
      refetch()
    } catch (err) {
      setActionError(err.message || 'Agent run failed')
    } finally {
      setAgentRunning(false)
    }
  }

  const handleDryRun = async () => {
    if (!emailId || agentRunning) return
    setAgentRunning(true)
    setActionError(null)
    try {
      await dryRunAgent(emailId)
      refetch()
    } catch (err) {
      setActionError(err.message || 'Dry run failed')
    } finally {
      setAgentRunning(false)
    }
  }

  const handleViewReasoning = async () => {
    if (!emailId || reasoningLoading) return
    setReasoningLoading(true)
    setActionError(null)
    try {
      const data = await getAgentReasoning(emailId)
      setReasoning(data)
      setExpandedReasoning(true)
    } catch (err) {
      setActionError(err.message || 'Failed to load reasoning')
    } finally {
      setReasoningLoading(false)
    }
  }

  if (!emailId) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-gray-500">
        <Brain className="w-16 h-16 mb-4 text-gray-700" />
        <p className="text-xl font-medium text-gray-400">Select an email thread</p>
        <p className="text-sm mt-2">Click on a row in Mission Control to view thread details</p>
        <button
          onClick={onBack}
          className="mt-6 px-4 py-2 bg-purple-600 hover:bg-purple-500 rounded-lg text-sm font-medium transition-colors"
        >
          Go to Mission Control
        </button>
      </div>
    )
  }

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
        <p className="text-lg font-medium mb-1">Failed to load thread</p>
        <p className="text-sm text-gray-500 mb-4">{error}</p>
        <button onClick={refetch} className="px-4 py-2 bg-purple-600 hover:bg-purple-500 rounded-lg text-sm font-medium transition-colors">
          Retry
        </button>
      </div>
    )
  }

  const emailData = thread?.email || thread
  const threadHistory = thread?.thread_history || thread?.history || []
  const sender = emailData?.sender_email || emailData?.sender || emailId
  const subject = emailData?.subject || '(No Subject)'
  const body = emailData?.body || emailData?.body_text || emailData?.content || 'No content available'
  const category = emailData?.category || '-'
  const sentiment = emailData?.sentiment || emailData?.analysis?.sentiment || '-'
  const urgency = emailData?.urgency || '-'
  const status = emailData?.status || 'new'

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <button
            onClick={onBack}
            className="p-2 hover:bg-gray-800 rounded-lg transition-colors"
          >
            <ArrowLeft className="w-5 h-5 text-gray-400" />
          </button>
          <div>
            <h2 className="text-xl font-bold text-white">{subject}</h2>
            <p className="text-sm text-gray-400">{sender}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className={`px-2 py-1 rounded-md text-xs font-medium ${sentimentColor(sentiment)}`}>
            {sentiment}
          </span>
          <span className="px-2 py-1 rounded-md text-xs font-medium bg-gray-800 text-gray-300">
            {status.replace(/_/g, ' ')}
          </span>
        </div>
      </div>

      {actionError && (
        <div className="flex items-center gap-3 px-4 py-3 bg-red-500/10 border border-red-500/20 rounded-xl text-sm text-red-400">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          {actionError}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-6">
            <h3 className="text-sm font-medium text-gray-400 uppercase tracking-wider mb-3">Email Body</h3>
            <div className="text-gray-200 whitespace-pre-wrap text-sm leading-relaxed">{body}</div>
          </div>

          {threadHistory.length > 0 && (
            <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-6">
              <h3 className="text-sm font-medium text-gray-400 uppercase tracking-wider mb-4">Thread History ({threadHistory.length})</h3>
              <div className="space-y-4">
                {threadHistory.map((msg, i) => (
                  <div key={i} className="border-l-2 border-gray-700 pl-4">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-sm font-medium text-gray-200">{msg.sender || msg.sender_email || 'Unknown'}</span>
                      <span className="text-xs text-gray-500">
                        {msg.timestamp ? new Date(msg.timestamp).toLocaleString() : ''}
                      </span>
                    </div>
                    <p className="text-sm text-gray-400">{msg.subject || '(No Subject)'}</p>
                    <p className="text-sm text-gray-500 mt-1 line-clamp-3">{msg.body || msg.content || msg.body_text || ''}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {sentimentTrend.length > 0 && (
            <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-6">
              <h3 className="text-sm font-medium text-gray-400 uppercase tracking-wider mb-4">Sentiment Trend</h3>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={sentimentTrend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                    <XAxis dataKey="date" stroke="#6b7280" tick={{ fontSize: 11 }} />
                    <YAxis stroke="#6b7280" tick={{ fontSize: 11 }} domain={[-1, 1]} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#111827', border: '1px solid #1f2937', borderRadius: '8px', fontSize: '12px' }}
                      labelStyle={{ color: '#9ca3af' }}
                    />
                    <Line type="monotone" dataKey="sentiment" stroke="#a855f7" strokeWidth={2} dot={{ fill: '#a855f7', r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>

        <div className="space-y-6">
          <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-6">
            <h3 className="text-sm font-medium text-gray-400 uppercase tracking-wider mb-4">Details</h3>
            <dl className="space-y-3">
              <div>
                <dt className="text-xs text-gray-500">Category</dt>
                <dd className="text-sm text-gray-200 mt-0.5">{category}</dd>
              </div>
              <div>
                <dt className="text-xs text-gray-500">Urgency</dt>
                <dd className="text-sm text-gray-200 mt-0.5">{urgency}</dd>
              </div>
              <div>
                <dt className="text-xs text-gray-500">Status</dt>
                <dd className="text-sm text-gray-200 mt-0.5">{status.replace(/_/g, ' ')}</dd>
              </div>
              <div>
                <dt className="text-xs text-gray-500">Sender</dt>
                <dd className="text-sm text-gray-200 mt-0.5 break-all">{sender}</dd>
              </div>
            </dl>
          </div>

          <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-6">
            <h3 className="text-sm font-medium text-gray-400 uppercase tracking-wider mb-4">Actions</h3>
            <div className="space-y-3">
              <button
                onClick={handleRunAgent}
                disabled={agentRunning}
                className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-purple-600 hover:bg-purple-500 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-colors"
              >
                {agentRunning ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                Run Agent
              </button>
              <button
                onClick={handleDryRun}
                disabled={agentRunning}
                className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-gray-800 hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-colors"
              >
                {agentRunning ? <Loader2 className="w-4 h-4 animate-spin" /> : <Eye className="w-4 h-4" />}
                Dry Run
              </button>
              <button
                onClick={handleViewReasoning}
                disabled={reasoningLoading}
                className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-gray-800 hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-colors"
              >
                {reasoningLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Brain className="w-4 h-4" />}
                View Reasoning
              </button>
            </div>
          </div>

          {reputation && (
            <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-6">
              <div className="flex items-center gap-2 mb-4">
                <Globe className="w-4 h-4 text-blue-400" />
                <h3 className="text-sm font-medium text-gray-400 uppercase tracking-wider">Web Intelligence</h3>
              </div>
              <dl className="space-y-3">
                <div>
                  <dt className="text-xs text-gray-500">Company</dt>
                  <dd className="text-sm text-gray-200 mt-0.5">{reputation.company_name || reputation.company || '-'}</dd>
                </div>
                <div>
                  <dt className="text-xs text-gray-500">Reputation</dt>
                  <dd className="text-sm text-gray-200 mt-0.5 capitalize">{reputation.reputation || reputation.rating || '-'}</dd>
                </div>
                {reputation.summary && (
                  <div>
                    <dt className="text-xs text-gray-500">Summary</dt>
                    <dd className="text-sm text-gray-400 mt-0.5">{reputation.summary}</dd>
                  </div>
                )}
              </dl>
            </div>
          )}

          {reasoning && expandedReasoning && (
            <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-6">
              <button
                onClick={() => setExpandedReasoning(!expandedReasoning)}
                className="flex items-center gap-2 w-full"
              >
                {expandedReasoning ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                <h3 className="text-sm font-medium text-gray-400 uppercase tracking-wider">Agent Reasoning</h3>
              </button>
              {expandedReasoning && (
                <div className="mt-4 space-y-3">
                  {(Array.isArray(reasoning.reasoning_log) ? reasoning.reasoning_log : reasoning.steps || reasoning || []).map((step, i) => (
                    <div key={i} className="border-l-2 border-purple-500/30 pl-4">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-xs font-medium text-purple-400">Step {i + 1}</span>
                      </div>
                      <p className="text-sm text-gray-300">
                        <span className="text-purple-300 font-medium">Thought:</span> {step.thought || step.content || '-'}
                      </p>
                      {step.action && step.action !== 'FINISH' && (
                        <p className="text-xs text-gray-400 mt-1">
                          <span className="text-blue-300 font-medium">Action:</span> {step.action}
                          {step.action_input ? `(${typeof step.action_input === 'string' ? step.action_input : JSON.stringify(step.action_input)})` : ''}
                        </p>
                      )}
                      {step.observation && (
                        <p className="text-xs text-gray-500 mt-1">
                          <span className="text-yellow-300 font-medium">Observation:</span> {step.observation.length > 200 ? step.observation.slice(0, 200) + '...' : step.observation}
                        </p>
                      )}
                      {step.action === 'FINISH' && (
                        <p className="text-xs text-emerald-400 mt-1 font-medium">FINISH{step.action_input?.summary ? `: ${step.action_input.summary}` : ''}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
