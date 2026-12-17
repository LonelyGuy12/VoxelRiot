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
  ai?: {
    mode: string
    zero_cost_mode: boolean
    allow_paid_models: boolean
    usage: {
      total_requests: number
      total_tokens: number
      estimated_cost_usd: number
      fallback_events: number
    }
  }
  render?: {
    backend: string
    preset: string
    ssao_enabled: boolean
    glow_enabled: boolean
    volumetric_fog_enabled: boolean
    shadow_quality: string
    msaa: number
  }
}

export interface AIModelItem {
  id: string
  provider: string
  display_name: string
  context_length: number
  supports_structured_output: boolean
  supports_json_object: boolean
  supports_vision: boolean
  is_free: boolean
  pricing_known: boolean
  zero_cost_eligible: boolean
  zero_cost_reason: string
}

export interface AIProviderItem {
  name: string
  config: {
    enabled: boolean
    base_url: string
    default_model: string
    timeout_seconds: number
    daily_request_budget: number
    free_tier_confirmed: boolean
    free_models_only: boolean
  }
  secret: {
    configured: boolean
    source: string
    masked_preview: string
  }
  health: {
    status: string
    healthy: boolean
    message: string
    avg_latency_ms: number
    success_count: number
    error_count: number
    recent_errors: { timestamp: string; error: string }[]
    circuit_open: boolean
    rate_limit?: {
      remaining_requests?: number | null
      limit_requests?: number | null
      remaining_tokens?: number | null
    } | null
  }
  daily_requests_used: number
  models: AIModelItem[]
}

export interface AIControlState {
  mode: string
  zero_cost_mode: boolean
  allow_paid_models: boolean
  fallback_order: string[]
  providers: AIProviderItem[]
  agents: Record<
    string,
    {
      provider: string
      model: string
      require_structured_output: boolean
      require_vision: boolean
      temperature: number | null
    }
  >
  usage: {
    total_requests: number
    total_tokens: number
    estimated_cost_usd: number
    fallback_events: number
    by_provider: Record<string, { requests: number; avg_latency_ms: number; estimated_cost_usd: number }>
    fallback_history: { timestamp: string; agent: string; from_provider: string; to_provider: string; model: string }[]
  }
}

export interface RenderStudioState {
  config: {
    backend: string
    preset: string
    ssao_enabled: boolean
    glow_enabled: boolean
    volumetric_fog_enabled: boolean
    shadow_quality: string
    msaa: number
  }
  capabilities: {
    active_backend: string
    active_preset: string
    presets: Record<
      string,
      { name: string; width: number; height: number; fps: number; ssao_enabled: boolean; glow_enabled: boolean; crf: number }
    >
    backends: Record<string, { available: boolean; detail: string }>
  }
  benchmarks: {
    id: number
    preset: string
    backend: string
    resolution: string
    fps: number
    tts_ms: number
    render_ms: number
    render_fps: number
    encode_ms: number
    total_ms: number
    peak_ram_mb: number
    free_disk_gb: number
    created_at: string | null
  }[]
}

export interface VisualInspectionItem {
  id: number
  episode_id: string
  revision_attempt: number
  total_score: number
  verdict: string
  category_scores: Record<string, number>
  defects: { category: string; severity: string; message: string }[]
  repair_actions: { action: string; reason: string }[]
  frame_urls: string[]
  vision_provider: string | null
  vision_model: string | null
  vision_notes: string
  created_at: string | null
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
