export interface OverviewData {
  studio: {
    name: string
    tagline: string
    default_channel: string
    channel_tagline: string
  }
  version: string
  system_health: {
    disk_free_gb: number
    disk_total_gb: number
    disk_used_pct: number
    cpu_cores: number
    load_1m: number
  }
  hardware: {
    os: string
    cpu: string
    ram_total_gb: number
    godot_version: string | null
    ollama_reachable: boolean
    ollama_models: string[]
    recommended_model: string
    tts_backends: string[]
  }
  scheduler: {
    scheduler_running: boolean
    autonomous_enabled: boolean
    running_job_id: string | null
    timezone: string
    publish_times: string[]
    scheduled_triggers: { id: string; next_run_time: string | null }[]
  }
  active_job: {
    id: string
    episode_id: string | null
    stage: string
    active_agent: string | null
    progress_pct: number
  } | null
  counts: {
    total_episodes: number
    qa_passed: number
    published: number
    failed: number
    dry_runs: number
  }
  analytics: AnalyticsSummary
  publishing_policy: {
    publishing_enabled: boolean
    dry_run: boolean
    emergency_kill_switch: boolean
    default_privacy_status: string
    youtube_configured: boolean
  }
}

export interface AnalyticsSummary {
  total_episodes: number
  episodes_with_analytics: number
  total_views: number
  total_likes: number
  total_subscribers_gained: number
  avg_percentage_viewed: number
  category_correlations: { name: string; sample_count: number; avg_score: number }[]
  character_combo_correlations: { name: string; sample_count: number; avg_score: number }[]
  duration_bucket_correlations: { name: string; sample_count: number; avg_score: number }[]
  note: string
}

export interface EpisodeSummary {
  id: string
  title: string
  category: string
  environment: string
  characters: string[]
  hook_text: string
  duration_sec: number
  status: string
  compute_cost_sec: number
  created_at: string | null
  video_url: string | null
  thumbnail_url: string | null
  qa_passed: boolean | null
  qa_failures: string[]
}

export interface EpisodeDetail extends EpisodeSummary {
  metadata: Record<string, unknown>
  script: {
    title: string
    hook: string
    beats: { character: string; dialogue: string; animation: string; expression: string; camera: string }[]
  } | null
  manifest: {
    total_frames: number
    fps: number
    width: number
    height: number
    dialogue_tracks: { line_id: string; character: string; text: string; start_sec: number; end_sec: number }[]
    camera_tracks: { shot_type: string; start_sec: number; end_sec: number; target_character: string }[]
  } | null
  quality_report: {
    passed: boolean
    checks: Record<string, unknown>
    failures: string[]
    warnings: string[]
  } | null
  publishing: {
    id: number
    youtube_video_id: string | null
    privacy_status: string
    dry_run: boolean
    status: string
    published_at: string | null
  }[]
}

export interface JobItem {
  id: string
  episode_id: string | null
  job_type: string
  status: string
  stage: string
  active_agent: string | null
  progress_pct: number
  retry_count: number
  error_message: string | null
  created_at: string | null
}

export async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(path)
  if (!res.ok) throw new Error(`API error ${res.status}`)
  return res.json() as Promise<T>
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) throw new Error(`API error ${res.status}`)
  return res.json() as Promise<T>
}

export async function apiPatch<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`API error ${res.status}`)
  return res.json() as Promise<T>
}
