import { useEffect, useState } from 'react'
import {
  Activity,
  Award,
  BarChart3,
  Bot,
  Box,
  CheckCircle2,
  Clapperboard,
  Cpu,
  Film,
  Globe2,
  Layers,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Settings as SettingsIcon,
  ShieldAlert,
  Sparkles,
  Square,
  Terminal,
  UploadCloud,
  Users,
  XCircle,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  apiGet,
  apiPatch,
  apiPost,
  type AnalyticsSummary,
  type EpisodeDetail,
  type EpisodeSummary,
  type JobItem,
  type OverviewData,
} from './api'
import { AIControlCenter } from './components/AIControlCenter'
import {
  QualityCenterPanel,
  RenderStudioPanel,
  VoicePreviewButton,
} from './components/RenderAndQualityStudio'
import {
  AssetStudioPanel,
  ReferenceStudioPanel,
  StoryboardStudioPanel,
} from './components/V3Studios'

type TabId =
  | 'overview'
  | 'pipeline'
  | 'episodes'
  | 'reference'
  | 'assets'
  | 'storyboard'
  | 'characters'
  | 'environments'
  | 'ai'
  | 'render'
  | 'quality'
  | 'analytics'
  | 'settings'

interface LogEntry {
  timestamp: string
  level: string
  logger: string
  event: string
  extra?: Record<string, unknown>
}

interface CharacterItem {
  id: string
  display_name: string
  role: string
  personality: string
  caption_color: string
  appearance: {
    skin_color: string
    torso_color: string
    leg_color: string
    accent_color: string
    hair_style: string
    accessories: string[]
  }
  voice: {
    macos_voice: string
    piper_model: string
    pitch_semitones: number
    speed_rate: number
  }
  supported_animations: string[]
  supported_expressions: string[]
}

interface EnvironmentItem {
  id: string
  display_name: string
  theme: string
  wall_color: string
  floor_color: string
  accent_color: string
  ambient_energy: number
  key_light_energy: number
  props: string[]
}

const PIPELINE_STAGES = [
  'ai_creation',
  'compiling',
  'rendering',
  'post_production',
  'quality_assurance',
  'qa_passed',
]

export default function App() {
  const [tab, setTab] = useState<TabId>('overview')
  const [overview, setOverview] = useState<OverviewData | null>(null)
  const [episodes, setEpisodes] = useState<EpisodeSummary[]>([])
  const [selectedEp, setSelectedEp] = useState<EpisodeDetail | null>(null)
  const [jobs, setJobs] = useState<JobItem[]>([])
  const [characters, setCharacters] = useState<CharacterItem[]>([])
  const [environments, setEnvironments] = useState<EnvironmentItem[]>([])
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null)
  const [settingsData, setSettingsData] = useState<Record<string, any> | null>(null)
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [wsConnected, setWsConnected] = useState(false)

  // Controls state
  const [themeHint, setThemeHint] = useState('')
  const [previewMode, setPreviewMode] = useState(false)
  const [offlineMode, setOfflineMode] = useState(false)
  const [actionBanner, setActionBanner] = useState<string | null>(null)

  const refreshAll = async () => {
    try {
      const [ov, eps, jbs, chars, envs, an, sets, lg] = await Promise.all([
        apiGet<OverviewData>('/api/overview'),
        apiGet<EpisodeSummary[]>('/api/episodes'),
        apiGet<JobItem[]>('/api/jobs'),
        apiGet<CharacterItem[]>('/api/characters'),
        apiGet<EnvironmentItem[]>('/api/environments'),
        apiGet<AnalyticsSummary>('/api/analytics'),
        apiGet<Record<string, any>>('/api/settings'),
        apiGet<{ logs: LogEntry[] }>('/api/logs?limit=80'),
      ])
      setOverview(ov)
      setEpisodes(eps)
      setJobs(jbs)
      setCharacters(chars)
      setEnvironments(envs)
      setAnalytics(an)
      setSettingsData(sets)
      setLogs(lg.logs)
    } catch (err) {
      console.error('Failed to refresh dashboard data', err)
    }
  }

  useEffect(() => {
    refreshAll()
    const timer = setInterval(refreshAll, 6000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/events`)
    ws.onopen = () => setWsConnected(true)
    ws.onclose = () => setWsConnected(false)
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data)
        if (msg.type === 'snapshot' && Array.isArray(msg.logs)) {
          setLogs(msg.logs)
        } else if (msg.type === 'log' && msg.data) {
          setLogs((prev) => [...prev.slice(-120), msg.data])
        } else if (msg.type === 'pipeline_progress') {
          refreshAll()
        }
      } catch {
        // ignore malformed WS frames
      }
    }
    return () => ws.close()
  }, [])

  const showToast = (msg: string) => {
    setActionBanner(msg)
    setTimeout(() => setActionBanner(null), 5000)
  }

  const handleGenerate = async () => {
    try {
      const res = await apiPost<{ job_id: string }>('/api/jobs/generate', {
        theme_hint: themeHint || null,
        preview: previewMode,
        offline: offlineMode,
      })
      showToast(`Queued production job ${res.job_id}`)
      setThemeHint('')
      setTab('pipeline')
      await refreshAll()
    } catch (e) {
      showToast(`Error queuing generation: ${String(e)}`)
    }
  }

  const handleToggleAutonomous = async () => {
    if (!overview) return
    const path = overview.scheduler.autonomous_enabled
      ? '/api/scheduler/pause'
      : '/api/scheduler/start'
    await apiPost(path)
    await refreshAll()
    showToast(
      overview.scheduler.autonomous_enabled
        ? 'Autonomous schedule paused'
        : 'Autonomous schedule started'
    )
  }

  const handleToggleKillSwitch = async () => {
    if (!overview) return
    const next = !overview.publishing_policy.emergency_kill_switch
    await apiPost('/api/scheduler/kill-switch', { enabled: next })
    await refreshAll()
    showToast(
      next
        ? 'EMERGENCY PUBLISHING KILL SWITCH ACTIVATED'
        : 'Publishing kill switch cleared'
    )
  }

  const openEpisode = async (id: string) => {
    const detail = await apiGet<EpisodeDetail>(`/api/episodes/${id}`)
    setSelectedEp(detail)
  }

  const handlePublish = async (episodeId: string, live: boolean) => {
    const res = await apiPost<Record<string, unknown>>(
      `/api/episodes/${episodeId}/publish`,
      { live }
    )
    showToast(`Publish result: ${String(res.status || res.message)}`)
    await openEpisode(episodeId)
    await refreshAll()
  }

  const handleSaveSettings = async (patch: Record<string, unknown>) => {
    const updated = await apiPatch<Record<string, any>>('/api/settings', patch)
    setSettingsData(updated)
    await refreshAll()
    showToast('Settings saved')
  }

  const navItems: { id: TabId; label: string; icon: React.ReactNode }[] = [
    { id: 'overview', label: 'Overview', icon: <Activity className="w-4 h-4" /> },
    { id: 'pipeline', label: 'Production Monitor', icon: <Layers className="w-4 h-4" /> },
    { id: 'episodes', label: 'Episode Library', icon: <Film className="w-4 h-4" /> },
    { id: 'reference', label: 'Reference Studio', icon: <Sparkles className="w-4 h-4" /> },
    { id: 'assets', label: 'Asset Studio', icon: <Box className="w-4 h-4" /> },
    { id: 'storyboard', label: 'Storyboard Studio', icon: <Clapperboard className="w-4 h-4" /> },
    { id: 'ai', label: 'AI Control Center', icon: <Cpu className="w-4 h-4" /> },
    { id: 'render', label: 'Render Studio', icon: <Clapperboard className="w-4 h-4" /> },
    { id: 'quality', label: 'Quality Center', icon: <Award className="w-4 h-4" /> },
    { id: 'characters', label: 'Character Studio', icon: <Users className="w-4 h-4" /> },
    { id: 'environments', label: 'Environment Studio', icon: <Globe2 className="w-4 h-4" /> },
    { id: 'analytics', label: 'Analytics', icon: <BarChart3 className="w-4 h-4" /> },
    { id: 'settings', label: 'Settings', icon: <SettingsIcon className="w-4 h-4" /> },
  ]

  return (
    <div className="min-h-screen bg-[#08090D] text-zinc-100 flex flex-col md:flex-row">
      {/* Sidebar */}
      <aside className="w-full md:w-64 shrink-0 border-b md:border-b-0 md:border-r border-zinc-800/80 bg-[#0B0D14] flex flex-col justify-between p-4">
        <div>
          <div className="flex items-center gap-3 px-2 py-2 mb-6">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-purple-500 to-sky-500 flex items-center justify-center shadow-lg shadow-purple-500/20">
              <Box className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight text-white">VoxelRiot</h1>
              <p className="text-[11px] text-sky-400 font-medium">
                {overview?.studio.default_channel ?? 'Blockheads.exe'}
              </p>
            </div>
          </div>

          <nav className="space-y-1">
            {navItems.map((item) => (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition ${
                  tab === item.id
                    ? 'bg-purple-500/15 text-purple-300 border border-purple-500/30'
                    : 'text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800/50 border border-transparent'
                }`}
              >
                {item.icon}
                {item.label}
              </button>
            ))}
          </nav>
        </div>

        <div className="mt-6 pt-4 border-t border-zinc-800/80 space-y-2 text-[11px]">
          <div className="flex items-center justify-between text-zinc-400">
            <span>Live Stream</span>
            <span className={wsConnected ? 'text-emerald-400' : 'text-amber-400'}>
              {wsConnected ? '● Connected' : '○ Reconnecting'}
            </span>
          </div>
          <div className="flex items-center justify-between text-zinc-400">
            <span>Free Disk</span>
            <span className="text-zinc-200">{overview?.system_health.disk_free_gb ?? '—'} GB</span>
          </div>
          <button
            onClick={handleToggleKillSwitch}
            className={`w-full mt-2 py-2 px-3 rounded-lg font-semibold flex items-center justify-center gap-1.5 transition ${
              overview?.publishing_policy.emergency_kill_switch
                ? 'bg-red-600 text-white hover:bg-red-500'
                : 'bg-red-500/10 text-red-400 border border-red-500/30 hover:bg-red-500/20'
            }`}
          >
            <ShieldAlert className="w-3.5 h-3.5" />
            {overview?.publishing_policy.emergency_kill_switch
              ? 'KILL SWITCH ACTIVE'
              : 'Emergency Stop Publishing'}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 p-5 md:p-8 overflow-y-auto">
        {actionBanner && (
          <div className="mb-4 px-4 py-2.5 rounded-lg bg-sky-500/15 border border-sky-500/30 text-sky-200 text-xs flex items-center justify-between">
            <span>{actionBanner}</span>
            <button onClick={() => setActionBanner(null)} className="text-sky-400 hover:text-white">
              Dismiss
            </button>
          </div>
        )}

        {/* OVERVIEW */}
        {tab === 'overview' && overview && (
          <div className="space-y-6">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div>
                <h2 className="text-xl font-bold text-white tracking-tight">
                  {overview.studio.name} Studio Control
                </h2>
                <p className="text-xs text-zinc-400 mt-0.5">
                  {overview.studio.tagline} • {overview.hardware.os} • {overview.hardware.cpu}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  onClick={handleToggleAutonomous}
                  className={`px-3.5 py-2 rounded-lg text-xs font-semibold flex items-center gap-2 border transition ${
                    overview.scheduler.autonomous_enabled
                      ? 'bg-amber-500/15 border-amber-500/30 text-amber-300 hover:bg-amber-500/25'
                      : 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/25'
                  }`}
                >
                  {overview.scheduler.autonomous_enabled ? (
                    <>
                      <Pause className="w-3.5 h-3.5" /> Pause Autonomous
                    </>
                  ) : (
                    <>
                      <Play className="w-3.5 h-3.5" /> Start Autonomous
                    </>
                  )}
                </button>
                <button
                  onClick={refreshAll}
                  className="px-3 py-2 rounded-lg text-xs bg-zinc-900 border border-zinc-800 text-zinc-300 hover:text-white flex items-center gap-1.5"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Refresh
                </button>
              </div>
            </div>

            {/* Quick Generate Bar */}
            <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-zinc-200 flex items-center gap-1.5">
                  <Sparkles className="w-4 h-4 text-purple-400" /> Generate New Episode
                </span>
                <span className="text-[11px] text-zinc-400">
                  LLM: {overview.hardware.recommended_model} • TTS: {overview.hardware.tts_backends[0] ?? 'synth'}
                </span>
              </div>
              <div className="flex flex-col md:flex-row gap-3">
                <input
                  value={themeHint}
                  onChange={(e) => setThemeHint(e.target.value)}
                  placeholder="Optional comedy theme seed (e.g., Bob brings a microwave to math class)..."
                  className="flex-1 bg-[#08090D] border border-zinc-800 rounded-lg px-3 py-2 text-xs text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-purple-500"
                />
                <label className="flex items-center gap-2 text-xs text-zinc-300 px-2">
                  <input
                    type="checkbox"
                    checked={previewMode}
                    onChange={(e) => setPreviewMode(e.target.checked)}
                    className="accent-purple-500"
                  />
                  Preview (540×960)
                </label>
                <label className="flex items-center gap-2 text-xs text-zinc-300 px-2">
                  <input
                    type="checkbox"
                    checked={offlineMode}
                    onChange={(e) => setOfflineMode(e.target.checked)}
                    className="accent-sky-500"
                  />
                  Offline Demo
                </label>
                <button
                  onClick={handleGenerate}
                  className="px-4 py-2 rounded-lg text-xs font-semibold bg-gradient-to-r from-purple-600 to-sky-600 hover:from-purple-500 hover:to-sky-500 text-white flex items-center justify-center gap-2"
                >
                  <Clapperboard className="w-3.5 h-3.5" /> Produce Episode
                </button>
              </div>
            </div>

            {/* KPI Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
              {[
                { label: 'Total Episodes', val: overview.counts.total_episodes, accent: 'text-white' },
                { label: 'QA Passed', val: overview.counts.qa_passed, accent: 'text-emerald-400' },
                { label: 'Published', val: overview.counts.published, accent: 'text-sky-400' },
                { label: 'Failed / Discarded', val: overview.counts.failed, accent: 'text-rose-400' },
                { label: 'Channel Views', val: overview.analytics.total_views, accent: 'text-purple-400' },
              ].map((kpi) => (
                <div key={kpi.label} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4">
                  <p className="text-[11px] text-zinc-400">{kpi.label}</p>
                  <p className={`text-2xl font-bold mt-1 ${kpi.accent}`}>{kpi.val}</p>
                </div>
              ))}
            </div>

            {/* Active Job + Schedule */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3">
                <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-2">
                  <Bot className="w-4 h-4 text-sky-400" /> Active Production State
                </h3>
                {overview.active_job ? (
                  <div className="space-y-2">
                    <div className="flex justify-between text-xs">
                      <span className="text-purple-300 font-medium">
                        {overview.active_job.stage} ({overview.active_job.active_agent ?? 'Engine'})
                      </span>
                      <span className="text-zinc-300">{overview.active_job.progress_pct}%</span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-zinc-800 overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-purple-500 to-sky-500 transition-all"
                        style={{ width: `${overview.active_job.progress_pct}%` }}
                      />
                    </div>
                    <p className="text-[11px] text-zinc-400">
                      Job: {overview.active_job.id} • Episode: {overview.active_job.episode_id ?? 'initializing'}
                    </p>
                  </div>
                ) : (
                  <p className="text-xs text-zinc-400">
                    Idle — ready to generate or waiting for scheduled trigger.
                  </p>
                )}
              </div>

              <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-2">
                <h3 className="text-xs font-semibold text-zinc-200">Scheduled Cadence ({overview.scheduler.timezone})</h3>
                <p className="text-xs text-zinc-400">
                  Daily slots: {overview.scheduler.publish_times.join(', ')} • Autonomous:{' '}
                  <span className={overview.scheduler.autonomous_enabled ? 'text-emerald-400' : 'text-amber-400'}>
                    {overview.scheduler.autonomous_enabled ? 'ENABLED' : 'PAUSED'}
                  </span>
                </p>
                <div className="text-[11px] text-zinc-400 space-y-1">
                  {overview.scheduler.scheduled_triggers.slice(0, 3).map((t) => (
                    <div key={t.id} className="flex justify-between">
                      <span>{t.id}</span>
                      <span className="text-zinc-300">{t.next_run_time ?? 'paused'}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PIPELINE */}
        {tab === 'pipeline' && (
          <div className="space-y-6">
            <h2 className="text-xl font-bold text-white">Production Pipeline & Live Logs</h2>

            {/* Stage visualization */}
            <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4">
              <div className="grid grid-cols-2 md:grid-cols-6 gap-2">
                {PIPELINE_STAGES.map((st, idx) => {
                  const active = overview?.active_job?.stage === st
                  return (
                    <div
                      key={st}
                      className={`p-3 rounded-lg border text-xs ${
                        active
                          ? 'bg-purple-500/20 border-purple-500 text-purple-200'
                          : 'bg-[#08090D] border-zinc-800 text-zinc-400'
                      }`}
                    >
                      <div className="text-[10px] uppercase tracking-wider opacity-70">Stage {idx + 1}</div>
                      <div className="font-semibold mt-0.5">{st.replace('_', ' ')}</div>
                    </div>
                  )
                })}
              </div>
            </div>

            {/* Jobs table */}
            <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3">
              <h3 className="text-xs font-semibold text-zinc-200">Production Jobs</h3>
              <div className="space-y-2">
                {jobs.length === 0 && <p className="text-xs text-zinc-500">No jobs recorded yet.</p>}
                {jobs.map((job) => (
                  <div
                    key={job.id}
                    className="flex flex-col md:flex-row md:items-center justify-between gap-2 p-3 rounded-lg bg-[#08090D] border border-zinc-800/80 text-xs"
                  >
                    <div>
                      <div className="font-medium text-zinc-200">
                        {job.id} <span className="text-zinc-500">({job.job_type})</span>
                      </div>
                      <div className="text-[11px] text-zinc-400">
                        Stage: {job.stage} • Status: {job.status} • Progress: {job.progress_pct}%
                        {job.error_message && <span className="text-rose-400 ml-2">{job.error_message}</span>}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {job.status === 'running' && (
                        <button
                          onClick={async () => {
                            await apiPost(`/api/jobs/${job.id}/cancel`)
                            await refreshAll()
                          }}
                          className="px-2.5 py-1 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30 flex items-center gap-1"
                        >
                          <Square className="w-3 h-3" /> Cancel
                        </button>
                      )}
                      {(job.status === 'failed' || job.status === 'pending_resume') && (
                        <button
                          onClick={async () => {
                            await apiPost(`/api/jobs/${job.id}/retry`)
                            await refreshAll()
                          }}
                          className="px-2.5 py-1 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30 flex items-center gap-1"
                        >
                          <RotateCcw className="w-3 h-3" /> Retry
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Live WebSocket Logs */}
            <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-2">
              <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-1.5">
                <Terminal className="w-4 h-4 text-purple-400" /> Real-time Redacted Logs
              </h3>
              <div className="h-64 overflow-y-auto rounded-lg bg-[#050609] border border-zinc-800/80 p-3 font-mono text-[11px] space-y-1">
                {logs.map((l, idx) => (
                  <div key={idx} className="text-zinc-300">
                    <span className="text-zinc-500">{l.timestamp?.slice(11, 19)} </span>
                    <span className={l.level === 'ERROR' ? 'text-rose-400' : 'text-sky-400'}>
                      [{l.level}]
                    </span>{' '}
                    <span className="text-purple-300">{l.event}</span>{' '}
                    <span className="text-zinc-400">
                      {l.extra && Object.keys(l.extra).length > 0 ? JSON.stringify(l.extra) : ''}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* EPISODE LIBRARY */}
        {tab === 'episodes' && (
          <div className="space-y-6">
            <h2 className="text-xl font-bold text-white">Episode Library</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {episodes.map((ep) => (
                <div
                  key={ep.id}
                  onClick={() => openEpisode(ep.id)}
                  className="cursor-pointer rounded-xl bg-[#0F121B] border border-zinc-800/80 hover:border-purple-500/50 transition overflow-hidden flex flex-col"
                >
                  <div className="h-44 bg-[#08090D] flex items-center justify-center overflow-hidden">
                    {ep.thumbnail_url ? (
                      <img src={ep.thumbnail_url} alt={ep.title} className="h-full object-cover" />
                    ) : (
                      <Film className="w-8 h-8 text-zinc-700" />
                    )}
                  </div>
                  <div className="p-4 space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="text-sm font-semibold text-white line-clamp-1">{ep.title}</h3>
                      {ep.qa_passed === true && <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />}
                      {ep.qa_passed === false && <XCircle className="w-4 h-4 text-rose-400 shrink-0" />}
                    </div>
                    <p className="text-[11px] text-zinc-400 line-clamp-2">{ep.hook_text || ep.category}</p>
                    <div className="flex items-center justify-between text-[11px] pt-1">
                      <span className="px-2 py-0.5 rounded bg-zinc-800 text-zinc-300">{ep.environment}</span>
                      <span className="text-sky-400 font-medium">{ep.duration_sec.toFixed(1)}s • {ep.status}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {selectedEp && (
              <div className="rounded-xl bg-[#0F121B] border border-purple-500/40 p-5 space-y-4">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="text-lg font-bold text-white">{selectedEp.title}</h3>
                    <p className="text-xs text-zinc-400">
                      {selectedEp.id} • {selectedEp.environment} • {selectedEp.characters.join(', ')}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handlePublish(selectedEp.id, false)}
                      className="px-3 py-1.5 rounded-lg text-xs bg-zinc-800 hover:bg-zinc-700 text-zinc-200 flex items-center gap-1"
                    >
                      <UploadCloud className="w-3.5 h-3.5" /> Dry-Run Publish
                    </button>
                    <button
                      onClick={() => handlePublish(selectedEp.id, true)}
                      className="px-3 py-1.5 rounded-lg text-xs bg-purple-600 hover:bg-purple-500 text-white flex items-center gap-1"
                    >
                      <UploadCloud className="w-3.5 h-3.5" /> Publish
                    </button>
                    <button
                      onClick={() => setSelectedEp(null)}
                      className="px-2.5 py-1.5 rounded-lg text-xs text-zinc-400 hover:text-white"
                    >
                      Close
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div className="bg-[#08090D] rounded-lg p-3 flex items-center justify-center">
                    {selectedEp.video_url ? (
                      <video
                        src={selectedEp.video_url}
                        controls
                        className="max-h-[420px] rounded-lg"
                      />
                    ) : (
                      <p className="text-xs text-zinc-500">Video file not generated yet.</p>
                    )}
                  </div>
                  <div className="space-y-3 text-xs">
                    <div className="p-3 rounded-lg bg-[#08090D] border border-zinc-800">
                      <h4 className="font-semibold text-purple-300 mb-1.5">QA Report</h4>
                      {selectedEp.quality_report ? (
                        <div className="space-y-1 text-[11px] text-zinc-300">
                          <div>Passed: {String(selectedEp.quality_report.passed)}</div>
                          <div>Checks: {JSON.stringify(selectedEp.quality_report.checks)}</div>
                          {selectedEp.quality_report.failures.length > 0 && (
                            <div className="text-rose-400">
                              Failures: {selectedEp.quality_report.failures.join('; ')}
                            </div>
                          )}
                        </div>
                      ) : (
                        <p className="text-zinc-500">Pending QA.</p>
                      )}
                    </div>
                    <div className="p-3 rounded-lg bg-[#08090D] border border-zinc-800 max-h-60 overflow-y-auto">
                      <h4 className="font-semibold text-sky-300 mb-1.5">Dialogue & Timeline</h4>
                      {(selectedEp.manifest?.dialogue_tracks ?? []).map((d) => (
                        <div key={d.line_id} className="mb-1.5 text-[11px]">
                          <span className="text-zinc-500">[{d.start_sec.toFixed(1)}s] </span>
                          <span className="text-purple-300 font-semibold">{d.character}: </span>
                          <span className="text-zinc-200">{d.text}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* CHARACTER STUDIO */}
        {tab === 'characters' && (
          <div className="space-y-4">
            <h2 className="text-xl font-bold text-white">Character Studio</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {characters.map((ch) => (
                <div key={ch.id} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div
                        className="w-10 h-10 rounded-lg border border-white/10"
                        style={{ backgroundColor: ch.appearance.torso_color }}
                      />
                      <div>
                        <h3 className="text-sm font-bold text-white">{ch.display_name}</h3>
                        <p className="text-[11px] text-sky-400">{ch.role}</p>
                      </div>
                    </div>
                    <span className="text-[11px] px-2 py-0.5 rounded bg-zinc-800 text-zinc-300">
                      Voice: {ch.voice.macos_voice} ({ch.voice.pitch_semitones}st)
                    </span>
                  </div>
                  <p className="text-xs text-zinc-300">{ch.personality}</p>
                  <div className="flex items-center justify-between gap-2 pt-1">
                    <div className="text-[11px] text-zinc-400">
                      Accessories: {ch.appearance.accessories.join(', ') || 'none'} • Expressions:{' '}
                      {ch.supported_expressions.length} • Animations: {ch.supported_animations.length}
                    </div>
                    <VoicePreviewButton characterId={ch.id} onToast={showToast} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* AI CONTROL CENTER */}
        {tab === 'ai' && <AIControlCenter onToast={showToast} />}

        {/* RENDER STUDIO */}
        {tab === 'render' && <RenderStudioPanel onToast={showToast} />}

        {/* QUALITY CENTER */}
        {tab === 'quality' && <QualityCenterPanel />}

        {/* ENVIRONMENT STUDIO */}
        {tab === 'environments' && (
          <div className="space-y-4">
            <h2 className="text-xl font-bold text-white">Environment Studio ({environments.length} Worlds)</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {environments.map((env) => (
                <div key={env.id} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-white">{env.display_name}</h3>
                    <span className="text-[10px] px-2 py-0.5 rounded bg-purple-500/15 text-purple-300">
                      {env.theme}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {[env.wall_color, env.floor_color, env.accent_color].map((col, idx) => (
                      <div
                        key={idx}
                        className="w-6 h-6 rounded border border-zinc-700"
                        style={{ backgroundColor: col }}
                        title={col}
                      />
                    ))}
                    <span className="text-[11px] text-zinc-400 ml-2">
                      Ambient {env.ambient_energy} / Key {env.key_light_energy}
                    </span>
                  </div>
                  <p className="text-[11px] text-zinc-400">Props: {env.props.join(', ')}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ANALYTICS */}
        {tab === 'analytics' && analytics && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold text-white">Performance Analytics</h2>
              <button
                onClick={async () => {
                  await apiPost('/api/analytics/refresh')
                  await refreshAll()
                  showToast('Analytics refreshed')
                }}
                className="px-3 py-2 rounded-lg text-xs bg-zinc-900 border border-zinc-800 text-zinc-200 hover:text-white flex items-center gap-1.5"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Sync YouTube Metrics
              </button>
            </div>
            <p className="text-xs text-amber-300/90 bg-amber-500/10 border border-amber-500/20 rounded-lg px-3 py-2">
              {analytics.note}
            </p>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4">
                <h3 className="text-xs font-semibold text-zinc-200 mb-3">Story Category Correlations</h3>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics.category_correlations}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1f2433" />
                      <XAxis dataKey="name" stroke="#9ca3af" fontSize={11} />
                      <YAxis stroke="#9ca3af" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: '#0f121b', borderColor: '#27273a' }} />
                      <Bar dataKey="avg_score" fill="#a855f7" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4">
                <h3 className="text-xs font-semibold text-zinc-200 mb-3">Character Combo Correlations</h3>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics.character_combo_correlations}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1f2433" />
                      <XAxis dataKey="name" stroke="#9ca3af" fontSize={11} />
                      <YAxis stroke="#9ca3af" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: '#0f121b', borderColor: '#27273a' }} />
                      <Bar dataKey="avg_score" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* SETTINGS */}
        {tab === 'settings' && settingsData && (
          <div className="space-y-5 max-w-3xl">
            <h2 className="text-xl font-bold text-white">Studio Configuration & Policies</h2>
            <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3 text-xs">
              <h3 className="font-semibold text-purple-300">Credentials Status (Secrets Never Exposed)</h3>
              <div className="flex flex-wrap gap-3 text-[11px]">
                <span className="px-2.5 py-1 rounded bg-zinc-900 border border-zinc-800">
                  Client Secrets: {settingsData.credentials_status.client_secrets_present ? 'Present' : 'Missing'}
                </span>
                <span className="px-2.5 py-1 rounded bg-zinc-900 border border-zinc-800">
                  OAuth Token: {settingsData.credentials_status.oauth_token_present ? 'Authorized' : 'Not Authorized'}
                </span>
              </div>
            </div>

            <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3 text-xs">
              <h3 className="font-semibold text-sky-300">AI & Audio Runtime</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <label className="space-y-1">
                  <span className="text-zinc-400">Ollama Host</span>
                  <input
                    value={settingsData.ollama.host}
                    onChange={(e) =>
                      setSettingsData({
                        ...settingsData,
                        ollama: { ...settingsData.ollama, host: e.target.value },
                      })
                    }
                    className="w-full bg-[#08090D] border border-zinc-800 rounded px-2.5 py-1.5"
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-zinc-400">LLM Model</span>
                  <input
                    value={settingsData.ollama.model}
                    onChange={(e) =>
                      setSettingsData({
                        ...settingsData,
                        ollama: { ...settingsData.ollama, model: e.target.value },
                      })
                    }
                    className="w-full bg-[#08090D] border border-zinc-800 rounded px-2.5 py-1.5"
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-zinc-400">TTS Provider</span>
                  <select
                    value={settingsData.tts.provider}
                    onChange={(e) =>
                      setSettingsData({
                        ...settingsData,
                        tts: { ...settingsData.tts, provider: e.target.value },
                      })
                    }
                    className="w-full bg-[#08090D] border border-zinc-800 rounded px-2.5 py-1.5"
                  >
                    <option value="auto">auto (piper -&gt; macos_say -&gt; synth)</option>
                    <option value="piper">piper</option>
                    <option value="macos_say">macos_say</option>
                    <option value="synth">synth</option>
                  </select>
                </label>
                <label className="space-y-1">
                  <span className="text-zinc-400">Episodes / Day</span>
                  <input
                    type="number"
                    min={1}
                    max={6}
                    value={settingsData.scheduler.episodes_per_day}
                    onChange={(e) =>
                      setSettingsData({
                        ...settingsData,
                        scheduler: {
                          ...settingsData.scheduler,
                          episodes_per_day: Number(e.target.value),
                        },
                      })
                    }
                    className="w-full bg-[#08090D] border border-zinc-800 rounded px-2.5 py-1.5"
                  />
                </label>
              </div>
              <div className="flex flex-wrap gap-4 pt-2">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={settingsData.publishing.dry_run}
                    onChange={(e) =>
                      setSettingsData({
                        ...settingsData,
                        publishing: { ...settingsData.publishing, dry_run: e.target.checked },
                      })
                    }
                  />
                  Dry-Run Publishing Only
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={settingsData.publishing.publishing_enabled}
                    onChange={(e) =>
                      setSettingsData({
                        ...settingsData,
                        publishing: {
                          ...settingsData.publishing,
                          publishing_enabled: e.target.checked,
                        },
                      })
                    }
                  />
                  Enable YouTube Uploads
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={settingsData.publishing.contains_synthetic_media}
                    onChange={(e) =>
                      setSettingsData({
                        ...settingsData,
                        publishing: {
                          ...settingsData.publishing,
                          contains_synthetic_media: e.target.checked,
                        },
                      })
                    }
                  />
                  Disclose Synthetic Media
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={settingsData.publishing.made_for_kids}
                    onChange={(e) =>
                      setSettingsData({
                        ...settingsData,
                        publishing: {
                          ...settingsData.publishing,
                          made_for_kids: e.target.checked,
                        },
                      })
                    }
                  />
                  Made for Kids
                </label>
              </div>
              <button
                onClick={() =>
                  handleSaveSettings({
                    ollama: settingsData.ollama,
                    tts: settingsData.tts,
                    scheduler: settingsData.scheduler,
                    publishing: settingsData.publishing,
                  })
                }
                className="px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-white font-semibold"
              >
                Save Configuration
              </button>
            </div>
          </div>
        )}
        {tab === 'reference' && <ReferenceStudioPanel />}
        {tab === 'assets' && <AssetStudioPanel />}
        {tab === 'storyboard' && <StoryboardStudioPanel onToast={showToast} />}
      </main>
    </div>
  )
}
