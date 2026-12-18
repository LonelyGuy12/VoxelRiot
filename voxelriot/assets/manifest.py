"""Structured Pydantic models for the persistent VoxelRiot Asset Manifest."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

MANIFEST_SCHEMA_VERSION = "3.0"


class AssetLicenseRecord(BaseModel):
    """License provenance for a generated or externally included asset."""

    source: str = "procedural_voxelriot"
    license_name: str = "CC0-1.0 / Original VoxelRiot Procedural"
    commercial_use_allowed: bool = True
    attribution_required: bool = False
    verified_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    notes: str = "100% original procedural asset generated locally at zero cost."


class AssetEntry(BaseModel):
    """Describes a reusable cached asset in the VoxelRiot library."""

    asset_id: str
    asset_type: str  # texture | outfit | hair | accessory | face_decal | prop | environment | vehicle | animal | vfx | animation | sound
    display_name: str
    category: str = "general"
    file_path: str = ""
    relative_path: str = ""
    geometry_info: dict[str, Any] = Field(default_factory=dict)
    material_info: dict[str, Any] = Field(default_factory=dict)
    collision_bounds: dict[str, list[float]] = Field(default_factory=dict)
    attachment_points: list[str] = Field(default_factory=list)
    supported_interactions: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    license: AssetLicenseRecord = Field(default_factory=AssetLicenseRecord)


class AssetManifest(BaseModel):
    """Persistent registry of all available procedural and cached assets."""

    schema_version: str = MANIFEST_SCHEMA_VERSION
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    texture_count: int = 0
    total_assets: int = 0
    entries: dict[str, AssetEntry] = Field(default_factory=dict)

    def register(self, entry: AssetEntry) -> None:
        self.entries[entry.asset_id] = entry
        self.total_assets = len(self.entries)
        self.texture_count = sum(
            1 for e in self.entries.values() if e.asset_type in {"texture", "face_decal"}
        )

    def get(self, asset_id: str) -> AssetEntry | None:
        return self.entries.get(asset_id)

    def by_type(self, asset_type: str) -> list[AssetEntry]:
        return [e for e in self.entries.values() if e.asset_type == asset_type]

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.generated_at = datetime.now(timezone.utc).isoformat()
        self.total_assets = len(self.entries)
        self.texture_count = sum(
            1 for e in self.entries.values() if e.asset_type in {"texture", "face_decal"}
        )
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "AssetManifest":
        if not path.exists():
            return cls()
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
