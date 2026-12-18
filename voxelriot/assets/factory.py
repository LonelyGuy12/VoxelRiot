"""Procedural Asset Factory managing cached textures, props, and manifest serialization."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from voxelriot.assets.manifest import AssetEntry, AssetLicenseRecord, AssetManifest
from voxelriot.assets.registry import (
    ANIMAL_IDS,
    ENVIRONMENT_CATALOG,
    HAIR_STYLES,
    PROP_CATALOG,
    TRANSFORMATION_IDS,
    VEHICLE_IDS,
    VFX_REGISTRY,
    CapabilityRegistry,
)
from voxelriot.assets.textures import OUTFIT_PRESETS, ProceduralTextureFactory


class ProceduralAssetFactory:
    """Coordinates generation and registration of all local procedural assets."""

    def __init__(self, assets_root: Path) -> None:
        self.assets_root = assets_root
        self.textures_dir = self.assets_root / "textures"
        self.manifest_path = self.assets_root / "manifest.json"
        self.texture_factory = ProceduralTextureFactory(self.textures_dir)
        self.manifest = AssetManifest.load(self.manifest_path)

    def build_all(self, overwrite: bool = False) -> AssetManifest:
        """Ensure every procedural texture & engine asset is registered in `assets/manifest.json`."""
        generated_textures = self.texture_factory.ensure_all(overwrite=overwrite)
        license_rec = AssetLicenseRecord()

        for asset_id, tex_path in sorted(generated_textures.items()):
            rel = str(tex_path.relative_to(self.assets_root))
            is_face = asset_id.startswith("face_")
            self.manifest.register(
                AssetEntry(
                    asset_id=asset_id,
                    asset_type="face_decal" if is_face else "texture",
                    display_name=asset_id.replace("_", " ").title(),
                    category="faces" if is_face else ("outfits" if "outfit" in asset_id or "pants" in asset_id or "shoe" in asset_id else "environment"),
                    file_path=str(tex_path),
                    relative_path=rel,
                    material_info={"format": "PNG", "alpha": is_face},
                    tags=[asset_id.split("_")[0], "procedural"],
                    license=license_rec,
                )
            )

        # Register modular outfit presets
        for oid, spec in OUTFIT_PRESETS.items():
            self.manifest.register(
                AssetEntry(
                    asset_id=f"outfit_{oid}",
                    asset_type="outfit",
                    display_name=oid.replace("_", " ").title(),
                    category=spec["style"],
                    relative_path=f"textures/outfits/chest_{oid}.png",
                    material_info=spec,
                    attachment_points=["torso", "arm_l", "arm_r"],
                    tags=[spec["style"], "modular_clothing"],
                    license=license_rec,
                )
            )

        # Register procedural hairstyles
        for hid in HAIR_STYLES:
            self.manifest.register(
                AssetEntry(
                    asset_id=f"hair_{hid}",
                    asset_type="hair",
                    display_name=hid.replace("_", " ").title(),
                    category="hair",
                    geometry_info={"generator": "godot_beveled_layered_hair", "style": hid},
                    attachment_points=["head"],
                    tags=["hair", "modular"],
                    license=license_rec,
                )
            )

        # Register procedural interactive props with anchor + collision bounds
        for pid, pinfo in PROP_CATALOG.items():
            bounds = pinfo["bounds"]
            self.manifest.register(
                AssetEntry(
                    asset_id=f"prop_{pid}",
                    asset_type="prop",
                    display_name=pid.replace("_", " ").title(),
                    category=pinfo["category"],
                    geometry_info={"generator": "godot_procedural_prop", "prop_id": pid},
                    collision_bounds={"size": bounds, "center": [0.0, bounds[1] * 0.5, 0.0]},
                    attachment_points=["hand_r", "hand_l", "surface_table", "floor"],
                    supported_interactions=list(pinfo["interactions"]),
                    tags=[pinfo["category"], "interactive"],
                    license=license_rec,
                )
            )

        # Register environments, vehicles, animals, transformations, VFX
        for eid in ENVIRONMENT_CATALOG:
            self.manifest.register(
                AssetEntry(
                    asset_id=f"env_{eid}",
                    asset_type="environment",
                    display_name=eid.replace("_", " ").title(),
                    category="set",
                    geometry_info={"generator": "godot_environment_builder", "env_id": eid},
                    tags=["environment", "seeded"],
                    license=license_rec,
                )
            )
        for vid in VEHICLE_IDS:
            self.manifest.register(
                AssetEntry(
                    asset_id=f"vehicle_{vid}",
                    asset_type="vehicle",
                    display_name=vid.replace("_", " ").title(),
                    category="transport",
                    geometry_info={"generator": "godot_vehicle_builder", "vehicle_id": vid},
                    supported_interactions=["drive_vehicle"],
                    tags=["vehicle", "blocky"],
                    license=license_rec,
                )
            )
        for aid in ANIMAL_IDS:
            self.manifest.register(
                AssetEntry(
                    asset_id=f"animal_{aid}",
                    asset_type="animal",
                    display_name=aid.replace("_", " ").title(),
                    category="creature",
                    geometry_info={"generator": "godot_animal_builder", "animal_id": aid},
                    tags=["animal", "blocky"],
                    license=license_rec,
                )
            )
        for tid in TRANSFORMATION_IDS:
            if tid == "none":
                continue
            self.manifest.register(
                AssetEntry(
                    asset_id=f"transform_{tid}",
                    asset_type="vfx",
                    display_name=f"Transform: {tid.replace('_', ' ').title()}",
                    category="transformation",
                    tags=["transformation"],
                    license=license_rec,
                )
            )
        for vfx_id in VFX_REGISTRY:
            if vfx_id == "none":
                continue
            self.manifest.register(
                AssetEntry(
                    asset_id=f"vfx_{vfx_id}",
                    asset_type="vfx",
                    display_name=vfx_id.replace("_", " ").title(),
                    category="vfx",
                    tags=["vfx"],
                    license=license_rec,
                )
            )

        self.manifest.save(self.manifest_path)
        return self.manifest

    def registry(self) -> CapabilityRegistry:
        return CapabilityRegistry(manifest=self.manifest)

    def stats(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for entry in self.manifest.entries.values():
            counts[entry.asset_type] = counts.get(entry.asset_type, 0) + 1
        return {
            "manifest_path": str(self.manifest_path),
            "total_assets": self.manifest.total_assets,
            "by_type": counts,
        }
