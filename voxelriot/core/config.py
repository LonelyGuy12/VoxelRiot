"""Centralized configuration loading, validation, and path safety."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class StudioConfig(BaseModel):
    name: str = "VoxelRiot"
    tagline: str = "Artificial intelligence. Artificial worlds. Real chaos."
    default_channel: str = "Blockheads.exe"
    channel_tagline: str = "Zero braincells. Unlimited chaos."


class PathsConfig(BaseModel):
    data_dir: Path = Path("./data")
    output_dir: Path = Path("./output")
    logs_dir: Path = Path("./logs")
    assets_dir: Path = Path("./assets")
    schemas_dir: Path = Path("./schemas")
    godot_dir: Path = Path("./godot")


class OllamaConfig(BaseModel):
    host: str = "http://127.0.0.1:11434"
    model: str = "qwen2.5:7b"
    low_memory_models: list[str] = Field(default_factory=lambda: ["qwen2.5:3b", "qwen2.5:1.5b"])
    min_ram_gb_for_default: float = 12.0
    min_free_disk_gb_for_pull: float = 6.0
    temperature: float = 0.75
    timeout_seconds: int = 120
    max_retries: int = 3


class AIProviderSettings(BaseModel):
    enabled: bool = True
    base_url: str = ""
    default_model: str = ""
    timeout_seconds: int = 60
    max_concurrent_requests: int = 2
    daily_request_budget: int = 200
    cooldown_seconds: int = 60
    free_tier_confirmed: bool = False
    free_models_only: bool = True


class AgentRouteConfig(BaseModel):
    provider: str = "auto"
    model: str = ""
    require_structured_output: bool = False
    require_vision: bool = False
    temperature: float | None = None


class AIConfig(BaseModel):
    mode: str = "hybrid"  # local | groq | openrouter | hybrid
    zero_cost_mode: bool = True
    allow_paid_models: bool = False
    cache_enabled: bool = True
    cache_ttl_seconds: int = 3600
    max_retries_per_provider: int = 2
    fallback_order: list[str] = Field(default_factory=lambda: ["groq", "openrouter", "ollama"])
    providers: dict[str, AIProviderSettings] = Field(
        default_factory=lambda: {
            "ollama": AIProviderSettings(
                enabled=True,
                base_url="http://127.0.0.1:11434",
                default_model="qwen2.5:7b",
                timeout_seconds=120,
                max_concurrent_requests=1,
                daily_request_budget=2000,
                cooldown_seconds=20,
                free_tier_confirmed=True,
                free_models_only=True,
            ),
            "groq": AIProviderSettings(
                enabled=True,
                base_url="https://api.groq.com/openai/v1",
                default_model="llama-3.3-70b-versatile",
                timeout_seconds=45,
                max_concurrent_requests=2,
                daily_request_budget=250,
                cooldown_seconds=60,
                free_tier_confirmed=False,
                free_models_only=True,
            ),
            "openrouter": AIProviderSettings(
                enabled=True,
                base_url="https://openrouter.ai/api/v1",
                default_model="openrouter/free",
                timeout_seconds=60,
                max_concurrent_requests=2,
                daily_request_budget=200,
                cooldown_seconds=60,
                free_tier_confirmed=True,
                free_models_only=True,
            ),
            "openai_compatible": AIProviderSettings(
                enabled=False,
                base_url="http://127.0.0.1:1234/v1",
                default_model="",
                timeout_seconds=60,
                max_concurrent_requests=2,
                daily_request_budget=500,
                cooldown_seconds=60,
                free_tier_confirmed=False,
                free_models_only=True,
            ),
        }
    )
    agents: dict[str, AgentRouteConfig] = Field(default_factory=dict)


class RenderConfig(BaseModel):
    backend: str = "godot"  # godot | blender
    preset: str = "high"  # preview | balanced | high | ultra | reference
    aspect_mode: str = "9:16"  # 9:16 | 3:4 | 16:9
    ssao_enabled: bool = True
    glow_enabled: bool = True
    volumetric_fog_enabled: bool = False
    shadow_quality: str = "high"
    msaa: int = 2
    supersample_scale: float = 1.0
    blender_engine: str = "EEVEE"


class VideoConfig(BaseModel):
    width: int = 1080
    height: int = 1920
    fps: int = 30
    min_duration_seconds: int = 20
    max_duration_seconds: int = 180
    duration_preset: str = "standard"  # micro | standard | extended | machinima
    preview_width: int = 540
    preview_height: int = 960
    preview_fps: int = 24
    reference_width: int = 720
    reference_height: int = 960
    reference_fps: int = 60
    subtitle_style: str = "reference"  # reference | classic
    video_codec: str = "libx264"
    audio_codec: str = "aac"
    crf: int = 18
    preset: str = "medium"
    target_lufs: float = -14.0
    true_peak_db: float = -1.5


class TTSConfig(BaseModel):
    provider: str = "auto"
    sample_rate: int = 22050
    cache_enabled: bool = True
    use_whisper_alignment: bool = False


class SchedulerConfig(BaseModel):
    timezone: str = "Asia/Kolkata"
    episodes_per_day: int = 2
    publish_times: list[str] = Field(default_factory=lambda: ["11:00", "19:30"])
    max_concurrent_jobs: int = 1
    max_retries: int = 3
    base_backoff_seconds: int = 30
    max_storage_gb: float = 8.0
    min_free_disk_gb: float = 2.5
    temp_retention_hours: int = 24
    exploration_rate: float = 0.25


class QualityConfig(BaseModel):
    min_duration_seconds: float = 15.0
    max_duration_seconds: float = 60.0
    max_silence_ratio: float = 0.45
    max_black_frame_ratio: float = 0.12
    max_frozen_ratio: float = 0.55
    max_peak_db: float = -0.05
    script_similarity_threshold: float = 0.78
    frame_duplicate_threshold: float = 0.92
    max_regeneration_attempts: int = 3


class APIConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8420


class CharacterAppearance(BaseModel):
    skin_color: str
    torso_color: str
    leg_color: str
    accent_color: str
    hair_style: str
    hair_color: str
    outfit_preset: str = ""
    pants_preset: str = "denim_blue"
    shoe_preset: str = "slate"
    body_type: str = "standard"  # standard | athletic | slim | bulky | kid
    accessories: list[str] = Field(default_factory=list)
    scale: list[float] = Field(default_factory=lambda: [1.0, 1.0, 1.0])
    glitch_fx: bool = False


class CharacterVoice(BaseModel):
    macos_voice: str = "Daniel"
    piper_model: str = "en_US-lessac-medium"
    pitch_semitones: float = 0.0
    speed_rate: float = 1.0
    volume_db: float = 0.0


class CharacterDef(BaseModel):
    id: str
    display_name: str
    role: str
    personality: str
    relationships: dict[str, str] = Field(default_factory=dict)
    appearance: CharacterAppearance
    clothing_variations: list[dict[str, str]] = Field(default_factory=list)
    voice: CharacterVoice
    caption_color: str = "#FFFFFF"
    behavior_traits: list[str] = Field(default_factory=list)
    supported_animations: list[str] = Field(default_factory=list)
    supported_expressions: list[str] = Field(default_factory=list)


class EnvironmentDef(BaseModel):
    id: str
    display_name: str
    theme: str
    wall_color: str
    floor_color: str
    accent_color: str
    ambient_light_color: str = "#FFFFFF"
    ambient_energy: float = 0.9
    key_light_energy: float = 1.2
    props: list[str] = Field(default_factory=list)
    spawn_points: dict[str, list[float]] = Field(default_factory=dict)
    camera_presets: dict[str, dict[str, Any]] = Field(default_factory=dict)


class PublishingPolicyConfig(BaseModel):
    publishing_enabled: bool = False
    dry_run: bool = True
    default_privacy_status: str = "private"
    allow_public_publishing: bool = False
    emergency_kill_switch: bool = False
    max_uploads_per_day: int = 2
    youtube_daily_quota_limit: int = 10000
    upload_quota_cost: int = 1600
    category_id: str = "23"
    made_for_kids: bool = False
    contains_synthetic_media: bool = True
    policy_acknowledged_by_owner: bool = False


class SafetyPolicyConfig(BaseModel):
    blocked_terms: list[str] = Field(default_factory=list)
    max_trend_text_chars: int = 500
    allow_external_assets_without_license: bool = False
    require_qa_pass_before_upload: bool = True


class EnvSettings(BaseSettings):
    """Environment-variable overrides (secrets kept out of YAML and DB)."""

    model_config = SettingsConfigDict(
        env_prefix="VOXELRIOT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    log_level: str = "INFO"
    data_dir: Path | None = None
    output_dir: Path | None = None
    logs_dir: Path | None = None
    database_url: str | None = None
    ollama_host: str | None = None
    ollama_model: str | None = None
    ollama_timeout_seconds: int | None = None
    godot_bin: str | None = None
    api_host: str | None = None
    api_port: int | None = None
    youtube_client_secrets: Path = Path("./config/secrets/client_secrets.json")
    youtube_token_path: Path = Path("./config/secrets/youtube_token.json")
    youtube_api_key: str = ""
    publishing_enabled: bool | None = None
    dry_run: bool | None = None
    emergency_kill_switch: bool | None = None
    ai_mode: str | None = None
    zero_cost_mode: bool | None = None


class AppConfig(BaseModel):
    """Unified validated VoxelRiot configuration."""

    root_dir: Path
    studio: StudioConfig = Field(default_factory=StudioConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    ai: AIConfig = Field(default_factory=AIConfig)
    render: RenderConfig = Field(default_factory=RenderConfig)
    video: VideoConfig = Field(default_factory=VideoConfig)
    tts: TTSConfig = Field(default_factory=TTSConfig)
    scheduler: SchedulerConfig = Field(default_factory=SchedulerConfig)
    quality: QualityConfig = Field(default_factory=QualityConfig)
    api: APIConfig = Field(default_factory=APIConfig)
    characters: dict[str, CharacterDef] = Field(default_factory=dict)
    environments: dict[str, EnvironmentDef] = Field(default_factory=dict)
    publishing: PublishingPolicyConfig = Field(default_factory=PublishingPolicyConfig)
    safety: SafetyPolicyConfig = Field(default_factory=SafetyPolicyConfig)
    env_settings: EnvSettings = Field(default_factory=EnvSettings)

    @property
    def database_url(self) -> str:
        if self.env_settings.database_url:
            return self.env_settings.database_url
        db_path = (self.resolve_path(self.paths.data_dir) / "voxelriot.db").resolve()
        return f"sqlite:///{db_path}"

    def resolve_path(self, rel_or_abs: Path | str) -> Path:
        p = Path(rel_or_abs)
        return p.resolve() if p.is_absolute() else (self.root_dir / p).resolve()

    def ensure_directories(self) -> None:
        for p in (
            self.paths.data_dir,
            self.paths.output_dir,
            self.paths.logs_dir,
            self.paths.assets_dir,
            self.paths.schemas_dir,
        ):
            self.resolve_path(p).mkdir(parents=True, exist_ok=True)
        for sub in ("voices", "sounds", "fonts", "licenses", "textures", "textures/faces", "textures/outfits", "textures/env"):
            (self.resolve_path(self.paths.assets_dir) / sub).mkdir(parents=True, exist_ok=True)
        for sub in ("episodes", "previews", "thumbnails", "tmp"):
            (self.resolve_path(self.paths.output_dir) / sub).mkdir(parents=True, exist_ok=True)


def ensure_within(path: Path, allowed_root: Path) -> Path:
    """Validate that a target path resolves strictly within an authorized directory."""
    resolved_target = path.resolve()
    resolved_root = allowed_root.resolve()
    if resolved_target != resolved_root and resolved_root not in resolved_target.parents:
        raise ValueError(f"Path '{resolved_target}' escapes allowed directory '{resolved_root}'")
    return resolved_target


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        loaded = yaml.safe_load(fh)
    return loaded if isinstance(loaded, dict) else {}


def find_project_root(start: Path | None = None) -> Path:
    """Locate repository root containing pyproject.toml or config/default.yaml."""
    env_root = os.environ.get("VOXELRIOT_ROOT")
    if env_root:
        return Path(env_root).resolve()
    cursor = (start or Path.cwd()).resolve()
    for candidate in (cursor, *cursor.parents):
        if (candidate / "config" / "default.yaml").exists():
            return candidate
    return cursor


def load_config(root_dir: Path | None = None) -> AppConfig:
    """Load YAML configs, runtime overrides, and environment overrides."""
    root = find_project_root(root_dir)
    config_dir = root / "config"

    default_raw = _read_yaml(config_dir / "default.yaml")
    chars_raw = _read_yaml(config_dir / "characters.yaml").get("characters", {})
    envs_raw = _read_yaml(config_dir / "environments.yaml").get("environments", {})
    policies_raw = _read_yaml(config_dir / "policies.yaml")

    env_settings = EnvSettings(_env_file=root / ".env")

    cfg = AppConfig(
        root_dir=root,
        studio=StudioConfig(**default_raw.get("studio", {})),
        paths=PathsConfig(**default_raw.get("paths", {})),
        ollama=OllamaConfig(**default_raw.get("ollama", {})),
        ai=AIConfig(**default_raw.get("ai", {})),
        render=RenderConfig(**default_raw.get("render", {})),
        video=VideoConfig(**default_raw.get("video", {})),
        tts=TTSConfig(**default_raw.get("tts", {})),
        scheduler=SchedulerConfig(**default_raw.get("scheduler", {})),
        quality=QualityConfig(**default_raw.get("quality", {})),
        api=APIConfig(**default_raw.get("api", {})),
        characters={k: CharacterDef(**v) for k, v in chars_raw.items()},
        environments={k: EnvironmentDef(**v) for k, v in envs_raw.items()},
        publishing=PublishingPolicyConfig(**policies_raw.get("publishing", {})),
        safety=SafetyPolicyConfig(**policies_raw.get("safety", {})),
        env_settings=env_settings,
    )

    # Apply persisted non-secret runtime overrides if present.
    overrides_path = cfg.resolve_path(cfg.paths.data_dir) / "runtime_settings.json"
    if overrides_path.exists():
        try:
            overrides = json.loads(overrides_path.read_text(encoding="utf-8"))
            apply_runtime_overrides(cfg, overrides)
        except Exception:
            pass

    # Environment variables take final precedence over file configs.
    if env_settings.data_dir is not None:
        cfg.paths.data_dir = env_settings.data_dir
    if env_settings.output_dir is not None:
        cfg.paths.output_dir = env_settings.output_dir
    if env_settings.logs_dir is not None:
        cfg.paths.logs_dir = env_settings.logs_dir
    if env_settings.ollama_host:
        cfg.ollama.host = env_settings.ollama_host
        if "ollama" in cfg.ai.providers:
            cfg.ai.providers["ollama"].base_url = env_settings.ollama_host
    if env_settings.ollama_model:
        cfg.ollama.model = env_settings.ollama_model
        if "ollama" in cfg.ai.providers:
            cfg.ai.providers["ollama"].default_model = env_settings.ollama_model
    if env_settings.ollama_timeout_seconds is not None:
        cfg.ollama.timeout_seconds = env_settings.ollama_timeout_seconds
        if "ollama" in cfg.ai.providers:
            cfg.ai.providers["ollama"].timeout_seconds = env_settings.ollama_timeout_seconds
    if env_settings.api_host:
        cfg.api.host = env_settings.api_host
    if env_settings.api_port is not None:
        cfg.api.port = env_settings.api_port
    if env_settings.publishing_enabled is not None:
        cfg.publishing.publishing_enabled = env_settings.publishing_enabled
    if env_settings.dry_run is not None:
        cfg.publishing.dry_run = env_settings.dry_run
    if env_settings.emergency_kill_switch is not None:
        cfg.publishing.emergency_kill_switch = env_settings.emergency_kill_switch
    if env_settings.ai_mode:
        cfg.ai.mode = env_settings.ai_mode
    if env_settings.zero_cost_mode is not None:
        cfg.ai.zero_cost_mode = env_settings.zero_cost_mode
        if cfg.ai.zero_cost_mode:
            cfg.ai.allow_paid_models = False

    return cfg


def apply_runtime_overrides(cfg: AppConfig, overrides: dict[str, Any]) -> None:
    """Apply validated non-secret runtime configuration patches onto AppConfig."""
    section_map = {
        "ollama": cfg.ollama,
        "render": cfg.render,
        "video": cfg.video,
        "tts": cfg.tts,
        "scheduler": cfg.scheduler,
        "quality": cfg.quality,
        "publishing": cfg.publishing,
    }
    for section_name, section_obj in section_map.items():
        patch = overrides.get(section_name)
        if isinstance(patch, dict):
            for key, value in patch.items():
                if hasattr(section_obj, key):
                    setattr(section_obj, key, value)

    ai_patch = overrides.get("ai")
    if isinstance(ai_patch, dict):
        for key in (
            "mode",
            "zero_cost_mode",
            "allow_paid_models",
            "cache_enabled",
            "cache_ttl_seconds",
            "max_retries_per_provider",
            "fallback_order",
        ):
            if key in ai_patch:
                setattr(cfg.ai, key, ai_patch[key])
        if cfg.ai.zero_cost_mode:
            cfg.ai.allow_paid_models = False
        prov_patch = ai_patch.get("providers")
        if isinstance(prov_patch, dict):
            for prov_name, prov_vals in prov_patch.items():
                if not isinstance(prov_vals, dict):
                    continue
                if prov_name in cfg.ai.providers:
                    target = cfg.ai.providers[prov_name]
                    for pk, pv in prov_vals.items():
                        if hasattr(target, pk):
                            setattr(target, pk, pv)
                else:
                    cfg.ai.providers[prov_name] = AIProviderSettings(**prov_vals)
        agent_patch = ai_patch.get("agents")
        if isinstance(agent_patch, dict):
            for ag_name, ag_vals in agent_patch.items():
                if isinstance(ag_vals, dict):
                    if ag_name in cfg.ai.agents:
                        target_ag = cfg.ai.agents[ag_name]
                        for ak, av in ag_vals.items():
                            if hasattr(target_ag, ak):
                                setattr(target_ag, ak, av)
                    else:
                        cfg.ai.agents[ag_name] = AgentRouteConfig(**ag_vals)


def save_runtime_overrides(cfg: AppConfig, overrides: dict[str, Any]) -> Path:
    """Persist runtime configuration overrides cleanly without secrets."""
    cfg.ensure_directories()
    overrides_path = cfg.resolve_path(cfg.paths.data_dir) / "runtime_settings.json"
    existing: dict[str, Any] = {}
    if overrides_path.exists():
        try:
            existing = json.loads(overrides_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}

    allowed_sections = {"ollama", "ai", "render", "video", "tts", "scheduler", "quality", "publishing"}
    for section, values in overrides.items():
        if section in allowed_sections and isinstance(values, dict):
            merged = dict(existing.get(section, {}))
            if section == "ai":
                for sub_key in ("providers", "agents"):
                    if isinstance(values.get(sub_key), dict):
                        sub_merged = dict(merged.get(sub_key, {}))
                        for item_k, item_v in values[sub_key].items():
                            if isinstance(item_v, dict):
                                cur_item = dict(sub_merged.get(item_k, {}))
                                cur_item.update(item_v)
                                sub_merged[item_k] = cur_item
                        merged[sub_key] = sub_merged
                for k, v in values.items():
                    if k not in ("providers", "agents"):
                        merged[k] = v
            else:
                merged.update(values)
            existing[section] = merged

    apply_runtime_overrides(cfg, existing)
    overrides_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return overrides_path
