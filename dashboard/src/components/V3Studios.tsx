import { useEffect, useState } from 'react'
import { BookOpen, Box, Camera, RefreshCw, Sparkles, Video } from 'lucide-react'
import { apiGet, apiPost } from '../api'

export function ReferenceStudioPanel() {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const res = await apiGet<any>('/api/v3/reference-analysis')
      setData(res)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  if (loading || !data) {
    return <div className="text-xs text-zinc-400">Loading Reference Studio metrics...</div>
  }

  const m = data.reference_metrics || {}
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <Video className="w-5 h-5 text-purple-400" /> Reference Benchmark Studio
          </h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Measured production targets derived from `docs/REFERENCE_ANALYSIS.md` alongside VoxelRiot 3.0 output.
          </p>
        </div>
        <button
          onClick={load}
          className="px-3 py-1.5 rounded-lg text-xs bg-zinc-800 hover:bg-zinc-700 text-zinc-200 flex items-center gap-1.5"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { k: 'Aspect & Resolution', v: `${m.resolution} (${m.aspect_ratio})` },
          { k: 'Frame Rate & Cuts', v: `${m.fps} FPS • ${m.cuts_detected} cuts` },
          { k: 'Median Cut Pacing', v: `${m.median_shot_sec}s / cut` },
          { k: 'Luminance / Saturation', v: `L=${m.mean_luma} • Sat=${m.mean_hsv_saturation}` },
        ].map((card) => (
          <div key={card.k} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4">
            <p className="text-[11px] text-zinc-400">{card.k}</p>
            <p className="text-sm font-bold text-white mt-1">{card.v}</p>
          </div>
        ))}
      </div>

      {data.v3_demo_video && (
        <div className="rounded-xl bg-[#0F121B] border border-purple-500/30 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold text-purple-300">
              VoxelRiot 3.0 Stress-Test Episode: The Kid Who Accidentally Became a Human Wi-Fi Router
            </h3>
            <span className="text-[11px] text-emerald-400 font-semibold">Rendered Locally (₹0)</span>
          </div>
          <video controls src={data.v3_demo_video} className="max-h-[420px] rounded-lg border border-zinc-800 mx-auto" />
        </div>
      )}

      {Array.isArray(data.v3_demo_frames) && data.v3_demo_frames.length > 0 && (
        <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3">
          <h3 className="text-xs font-semibold text-zinc-200">VoxelRiot 3.0 Showcase Frames</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {data.v3_demo_frames.map((url: string) => (
              <img key={url} src={url} alt="V3 demo frame" className="rounded-lg border border-zinc-800 w-full object-cover" />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export function AssetStudioPanel() {
  const [data, setData] = useState<any>(null)
  const [filter, setFilter] = useState<string>('all')

  useEffect(() => {
    apiGet<any>('/api/v3/assets').then(setData).catch(() => {})
  }, [])

  if (!data) {
    return <div className="text-xs text-zinc-400">Loading Procedural Asset Factory...</div>
  }

  const byType: Record<string, number> = data.stats?.by_type || {}
  const caps = data.capabilities || {}
  const samples = (data.sample_textures || []).filter((t: any) => filter === 'all' || t.category === filter)

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <Box className="w-5 h-5 text-sky-400" /> Procedural Asset Studio ({data.stats?.total_assets ?? 0} Registered Assets)
          </h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            CC0-1.0 original procedural clothing panels, layered 2D cartoon face decals, VFX, props, crowds, vehicles & animals.
          </p>
        </div>
        <div className="flex gap-1.5">
          {['all', 'outfits', 'faces', 'environment'].map((cat) => (
            <button
              key={cat}
              onClick={() => setFilter(cat)}
              className={`px-3 py-1.5 rounded-lg text-xs capitalize ${
                filter === cat ? 'bg-sky-500/20 text-sky-300 border border-sky-500/40' : 'bg-zinc-900 text-zinc-400 border border-zinc-800'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-3 md:grid-cols-6 gap-2.5">
        {Object.entries(byType).map(([k, v]) => (
          <div key={k} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-3">
            <p className="text-[10px] uppercase text-zinc-400">{k}</p>
            <p className="text-lg font-bold text-white mt-0.5">{v}</p>
          </div>
        ))}
      </div>

      <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3">
        <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-1.5">
          <Sparkles className="w-4 h-4 text-purple-400" /> Transformations ({caps.transformations?.length ?? 0}) & VFX ({caps.vfx?.length ?? 0})
        </h3>
        <div className="flex flex-wrap gap-1.5">
          {(caps.transformations || []).map((tf: string) => (
            <span key={tf} className="px-2 py-0.5 rounded bg-purple-500/15 border border-purple-500/30 text-[11px] text-purple-300">
              {tf}
            </span>
          ))}
          {(caps.vfx || []).slice(0, 18).map((vx: string) => (
            <span key={vx} className="px-2 py-0.5 rounded bg-sky-500/10 border border-sky-500/25 text-[11px] text-sky-300">
              {vx}
            </span>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-6 gap-3">
        {samples.map((tex: any) => (
          <div key={tex.id} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-2.5 flex flex-col items-center gap-2">
            <img src={tex.url} alt={tex.name} className="w-20 h-20 object-contain rounded bg-zinc-900/90 p-1" />
            <span className="text-[10px] text-zinc-300 text-center truncate w-full">{tex.name}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

export function StoryboardStudioPanel({ onToast }: { onToast: (msg: string) => void }) {
  const [board, setBoard] = useState<any>(null)
  const [bible, setBible] = useState<any>(null)

  useEffect(() => {
    apiGet<any>('/api/v3/storyboard').then(setBoard).catch(() => {})
    apiGet<any>('/api/v3/story-bible').then(setBible).catch(() => {})
  }, [])

  const invalidateShot = async (shotId: string) => {
    const res = await apiPost<any>(`/api/v3/shots/${shotId}/invalidate`, {})
    onToast(`Invalidated cache for ${shotId} (${res.invalidated_files} files cleared)`)
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white flex items-center gap-2">
          <Camera className="w-5 h-5 text-emerald-400" /> Hierarchical Storyboard & Story Bible
        </h2>
        <p className="text-xs text-zinc-400 mt-0.5">
          Inspect Shot-Level production plans, active transformations, crowd states, and persistent Blockville lore.
        </p>
      </div>

      {bible && (
        <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-2">
          <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-1.5">
            <BookOpen className="w-4 h-4 text-amber-400" /> {bible.universe_name} • World Continuity Rules
          </h3>
          <ul className="text-xs text-zinc-400 grid grid-cols-1 md:grid-cols-2 gap-1.5">
            {(bible.established_rules || []).map((r: string) => (
              <li key={r} className="bg-[#08090D] border border-zinc-800/60 px-2.5 py-1.5 rounded">
                • {r}
              </li>
            ))}
          </ul>
        </div>
      )}

      {board?.scenes && (
        <div className="space-y-4">
          <div className="flex items-center justify-between text-xs text-zinc-300">
            <span className="font-semibold text-white">{board.title}</span>
            <span>{board.scenes.length} Scenes • {board.shots?.length ?? 0} Total Shots</span>
          </div>
          {board.scenes.map((sc: any) => (
            <div key={sc.scene_id} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold text-sky-300">
                  {sc.scene_id.toUpperCase()} — {sc.title} ({sc.environment})
                </h4>
                <span className="text-[11px] text-zinc-400">{sc.lighting}</span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {(sc.shots || []).map((sh: any) => (
                  <div key={sh.shot_id} className="rounded-lg bg-[#08090D] border border-zinc-800/80 p-2.5 space-y-1 text-[11px]">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-purple-300">{sh.shot_id} ({sh.camera?.shot_type || sh.camera?.type})</span>
                      <button
                        onClick={() => invalidateShot(sh.shot_id)}
                        className="px-2 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-[10px]"
                      >
                        Invalidate Cache
                      </button>
                    </div>
                    <p className="text-zinc-300">{sh.narration_text || sh.narration || sh.dialogue_text || sh.purpose}</p>
                    <p className="text-zinc-500">
                      Dur: {sh.duration_sec ?? sh.duration}s • FX: {(sh.effects || []).map((e: any) => e.type).join(', ') || 'none'}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
