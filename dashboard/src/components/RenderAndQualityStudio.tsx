import { useEffect, useState } from 'react'
import { Award, Film, Gauge, Play, Sparkles } from 'lucide-react'
import {
  apiGet,
  apiPatch,
  apiPost,
  type RenderStudioState,
  type VisualInspectionItem,
} from '../api'

export function RenderStudioPanel({ onToast }: { onToast: (m: string) => void }) {
  const [studio, setStudio] = useState<RenderStudioState | null>(null)
  const [runningBench, setRunningBench] = useState(false)

  const load = async () => {
    const data = await apiGet<RenderStudioState>('/api/render/studio')
    setStudio(data)
  }

  useEffect(() => {
    load()
  }, [])

  const updateRender = async (patch: Record<string, unknown>) => {
    await apiPatch('/api/settings', { render: patch })
    await load()
    onToast('Render configuration updated')
  }

  const runBench = async () => {
    setRunningBench(true)
    try {
      await apiPost('/api/render/benchmark', { presets: ['preview', 'balanced'] })
      await load()
      onToast('Hardware benchmark completed')
    } catch (e) {
      onToast(`Benchmark failed: ${String(e)}`)
    } finally {
      setRunningBench(false)
    }
  }

  if (!studio) return <div className="text-xs text-zinc-400">Loading Render Studio...</div>

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <Film className="w-5 h-5 text-purple-400" /> Render Studio
          </h2>
          <p className="text-xs text-zinc-400">Godot 4 Forward+ quality presets, lighting options & hardware benchmarks</p>
        </div>
        <button
          onClick={runBench}
          disabled={runningBench}
          className="px-3.5 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-xs font-semibold text-white flex items-center gap-2 disabled:opacity-50"
        >
          <Gauge className="w-3.5 h-3.5" />
          {runningBench ? 'Benchmarking...' : 'Run Quick Benchmark'}
        </button>
      </div>

      {/* Backends */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {Object.entries(studio.capabilities.backends).map(([bname, info]) => (
          <div key={bname} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 flex items-center justify-between">
            <div>
              <div className="text-sm font-bold text-white uppercase">{bname}</div>
              <div className="text-[11px] text-zinc-400 mt-0.5">{info.detail}</div>
            </div>
            <button
              disabled={!info.available}
              onClick={() => updateRender({ backend: bname })}
              className={`px-3 py-1.5 rounded text-xs font-semibold ${
                studio.config.backend === bname
                  ? 'bg-sky-600 text-white'
                  : 'bg-zinc-900 border border-zinc-700 text-zinc-300 disabled:opacity-40'
              }`}
            >
              {studio.config.backend === bname ? 'Active' : info.available ? 'Select' : 'Unavailable'}
            </button>
          </div>
        ))}
      </div>

      {/* Quality Presets */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {Object.values(studio.capabilities.presets).map((p) => {
          const active = studio.config.preset === p.name
          return (
            <button
              key={p.name}
              onClick={() =>
                updateRender({
                  preset: p.name,
                  ssao_enabled: p.ssao_enabled,
                  glow_enabled: p.glow_enabled,
                })
              }
              className={`text-left rounded-xl p-4 border transition ${
                active
                  ? 'bg-purple-500/15 border-purple-500/50 text-white'
                  : 'bg-[#0F121B] border-zinc-800/80 text-zinc-300 hover:border-zinc-700'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-bold uppercase">{p.name}</span>
                {active && <Sparkles className="w-4 h-4 text-purple-300" />}
              </div>
              <div className="text-xs text-sky-400 mt-1">
                {p.width}x{p.height} @ {p.fps}fps
              </div>
              <div className="text-[11px] text-zinc-400 mt-1">
                SSAO: {p.ssao_enabled ? 'On' : 'Off'} • CRF {p.crf}
              </div>
            </button>
          )
        })}
      </div>

      {/* Rendering Feature Toggles */}
      <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 flex flex-wrap gap-6 text-xs">
        <label className="flex items-center gap-2 text-zinc-200">
          <input
            type="checkbox"
            checked={studio.config.ssao_enabled}
            onChange={(e) => updateRender({ ssao_enabled: e.target.checked })}
          />
          SSAO Contact Shadows
        </label>
        <label className="flex items-center gap-2 text-zinc-200">
          <input
            type="checkbox"
            checked={studio.config.glow_enabled}
            onChange={(e) => updateRender({ glow_enabled: e.target.checked })}
          />
          Selective Bloom Glow
        </label>
        <label className="flex items-center gap-2 text-zinc-200">
          <input
            type="checkbox"
            checked={studio.config.volumetric_fog_enabled}
            onChange={(e) => updateRender({ volumetric_fog_enabled: e.target.checked })}
          />
          Volumetric Atmosphere Fog
        </label>
      </div>

      {/* Benchmarks Table */}
      <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-2">
        <h3 className="text-sm font-semibold text-white">Benchmark Runs</h3>
        {studio.benchmarks.length === 0 ? (
          <p className="text-xs text-zinc-500">No benchmark runs yet. Click "Run Quick Benchmark" above.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="text-zinc-400 border-b border-zinc-800">
                <th className="py-2">Preset</th>
                <th className="py-2">Resolution</th>
                <th className="py-2">Render FPS</th>
                <th className="py-2">Render ms</th>
                <th className="py-2">Encode ms</th>
                <th className="py-2">Free Disk</th>
              </tr>
            </thead>
            <tbody>
              {studio.benchmarks.map((b) => (
                <tr key={b.id} className="border-b border-zinc-800/50 text-zinc-300">
                  <td className="py-1.5 font-semibold uppercase">{b.preset}</td>
                  <td className="py-1.5">{b.resolution}</td>
                  <td className="py-1.5 text-sky-400">{b.render_fps}</td>
                  <td className="py-1.5">{b.render_ms} ms</td>
                  <td className="py-1.5">{b.encode_ms} ms</td>
                  <td className="py-1.5">{b.free_disk_gb} GB</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}

export function QualityCenterPanel() {
  const [items, setItems] = useState<VisualInspectionItem[]>([])

  useEffect(() => {
    apiGet<VisualInspectionItem[]>('/api/quality/inspections').then(setItems).catch(() => {})
  }, [])

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white flex items-center gap-2">
          <Award className="w-5 h-5 text-emerald-400" /> Quality & Visual Inspection Center
        </h2>
        <p className="text-xs text-zinc-400">100-point rubric scorecards, extracted frames, defects & targeted revisions</p>
      </div>

      {items.length === 0 ? (
        <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-6 text-xs text-zinc-400">
          No visual inspection reports recorded yet. Generate an episode to inspect frames and quality metrics.
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((ins) => (
            <div key={ins.id} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-sm font-bold text-white">{ins.episode_id}</span>
                  <span className="text-[11px] text-zinc-400 ml-2">
                    Revision #{ins.revision_attempt} • {ins.vision_provider ? `${ins.vision_provider}:${ins.vision_model}` : 'Deterministic CV'}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-lg font-bold text-sky-400">{ins.total_score}/100</span>
                  <span
                    className={`text-[11px] px-2 py-0.5 rounded-full uppercase font-semibold ${
                      ins.verdict === 'approve'
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : ins.verdict === 'revise'
                          ? 'bg-amber-500/20 text-amber-300'
                          : 'bg-red-500/20 text-red-300'
                    }`}
                  >
                    {ins.verdict}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
                {Object.entries(ins.category_scores).map(([cat, score]) => (
                  <div key={cat} className="bg-[#08090D] rounded p-2 border border-zinc-800/60">
                    <div className="text-zinc-400">{cat.replace('_', ' ')}</div>
                    <div className="text-white font-semibold mt-0.5">{score}</div>
                  </div>
                ))}
              </div>

              <p className="text-xs text-zinc-400">{ins.vision_notes}</p>

              {ins.frame_urls.length > 0 && (
                <div className="flex gap-2 overflow-x-auto pb-1">
                  {ins.frame_urls.map((url, idx) => (
                    <img
                      key={idx}
                      src={url}
                      alt={`Frame ${idx}`}
                      className="h-36 rounded-lg border border-zinc-800 object-cover"
                    />
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export function VoicePreviewButton({
  characterId,
  onToast,
}: {
  characterId: string
  onToast: (m: string) => void
}) {
  const [playing, setPlaying] = useState(false)
  const trigger = async () => {
    setPlaying(true)
    try {
      const res = await apiPost<{ audio_url: string; provider: string }>(
        `/api/characters/${characterId}/voice-preview`
      )
      const audio = new Audio(`${res.audio_url}?t=${Date.now()}`)
      await audio.play()
      onToast(`Playing ${characterId} voice preview (${res.provider})`)
    } catch (e) {
      onToast(`Voice preview error: ${String(e)}`)
    } finally {
      setPlaying(false)
    }
  }
  return (
    <button
      onClick={trigger}
      disabled={playing}
      className="px-2.5 py-1 rounded bg-sky-600/20 border border-sky-500/30 hover:bg-sky-600/30 text-[11px] text-sky-300 flex items-center gap-1"
    >
      <Play className="w-3 h-3" /> Preview Voice
    </button>
  )
}
