"""Authoritative Capability Registry & Automatic Asset-Gap Resolver."""

from __future__ import annotations

from difflib import get_close_matches
from pathlib import Path
from typing import Any

from voxelriot.assets.manifest import AssetManifest
from voxelriot.assets.textures import (
    BROW_VARIANTS,
    EYE_VARIANTS,
    FACE_FX_VARIANTS,
    MOUTH_VARIANTS,
    OUTFIT_PRESETS,
)

HAIR_STYLES: tuple[str, ...] = (
    "messy_tuft",
    "spiky_crop",
    "sleek_bob",
    "flat_top_gray",
    "voxel_crown",
    "side_part_dad",
    "pigtails",
    "high_bun",
    "curly_fro",
    "emo_bangs",
    "ponytail",
    "buzz_fade",
    "wavy_surfer",
    "twin_braids",
    "bald_gleam",
)

ACCESSORY_IDS: tuple[str, ...] = (
    "backpack_strap",
    "red_tie",
    "red_sneakers",
    "round_glasses",
    "sunglasses",
    "neon_visor",
    "mustache",
    "backward_cap",
    "forward_cap",
    "beanie",
    "top_hat",
    "wizard_hat",
    "wifi_antenna",
    "cape",
    "headphones",
    "bowtie",
    "lab_goggles",
    "gold_chain",
    "shoulder_badge",
    "halo_ring",
)

TRANSFORMATION_IDS: tuple[str, ...] = (
    "none",
    "shadow_silhouette",
    "glowing_body",
    "electrified",
    "giant",
    "miniature",
    "ghost",
    "robot",
    "fire_powered",
    "ice_powered",
    "energy_powered",
    "costume_swap",
    "dirt_damage",
    "invisible",
    "magic_sparkle",
)

EXPRESSION_IDS: tuple[str, ...] = (
    "neutral",
    "happy",
    "smile",
    "angry",
    "shocked",
    "shock",
    "scared",
    "confused",
    "embarrassed",
    "sad",
    "frown",
    "crying",
    "suspicious",
    "smug",
    "laughing",
    "exhausted",
    "blank",
    "exaggerated_comedy",
    "panic",
    "sarcastic",
    "wide_eyed",
    "determined",
    "skeptical",
    "shadow_grin",
)

PROP_INTERACTIONS: tuple[str, ...] = (
    "pick_up_object",
    "hold_object",
    "put_down_object",
    "throw_object",
    "open_door",
    "close_door",
    "sit_furniture",
    "lie_bed",
    "use_phone",
    "read_book",
    "eat_food",
    "carry_box",
    "push_object",
    "press_button",
    "drive_vehicle",
    "hold_microphone",
    "give_object",
)

PROP_CATALOG: dict[str, dict[str, Any]] = {
    "phone": {"category": "electronics", "interactions": ["pick_up_object", "hold_object", "use_phone", "give_object"], "bounds": [0.10, 0.18, 0.02]},
    "book": {"category": "school", "interactions": ["pick_up_object", "hold_object", "read_book", "throw_object"], "bounds": [0.28, 0.05, 0.34]},
    "homework_paper": {"category": "school", "interactions": ["pick_up_object", "hold_object", "read_book", "throw_object"], "bounds": [0.28, 0.02, 0.36]},
    "microphone": {"category": "stage", "interactions": ["hold_microphone", "pick_up_object", "hold_object"], "bounds": [0.08, 0.28, 0.08]},
    "sandwich": {"category": "food", "interactions": ["eat_food", "pick_up_object", "hold_object"], "bounds": [0.18, 0.09, 0.18]},
    "pizza_box": {"category": "food", "interactions": ["carry_box", "put_down_object", "eat_food"], "bounds": [0.46, 0.08, 0.46]},
    "lasagna_tray": {"category": "food", "interactions": ["carry_box", "put_down_object", "eat_food"], "bounds": [0.48, 0.10, 0.34]},
    "cardboard_box": {"category": "utility", "interactions": ["carry_box", "pick_up_object", "put_down_object", "push_object"], "bounds": [0.44, 0.38, 0.44]},
    "wifi_router": {"category": "electronics", "interactions": ["pick_up_object", "hold_object", "press_button", "drop_object"], "bounds": [0.32, 0.18, 0.22]},
    "tablet": {"category": "electronics", "interactions": ["hold_object", "use_phone", "read_book"], "bounds": [0.28, 0.02, 0.22]},
    "popcorn_bucket": {"category": "food", "interactions": ["hold_object", "eat_food", "throw_object"], "bounds": [0.26, 0.34, 0.26]},
    "glow_card": {"category": "magic", "interactions": ["hold_object", "give_object"], "bounds": [0.22, 0.28, 0.02]},
    "trophy": {"category": "stage", "interactions": ["hold_object", "pick_up_object", "give_object"], "bounds": [0.22, 0.36, 0.22]},
    "flashlight": {"category": "utility", "interactions": ["hold_object", "press_button"], "bounds": [0.08, 0.08, 0.32]},
    "soda_can": {"category": "food", "interactions": ["hold_object", "eat_food", "throw_object"], "bounds": [0.08, 0.16, 0.08]},
    "notebook": {"category": "school", "interactions": ["read_book", "write", "hold_object"], "bounds": [0.28, 0.04, 0.36]},
    "lawnmower": {"category": "yard", "interactions": ["push_object"], "bounds": [0.64, 0.90, 1.05]},
    "backpack_prop": {"category": "school", "interactions": ["pick_up_object", "carry_box", "put_down_object"], "bounds": [0.36, 0.48, 0.24]},
}

VEHICLE_IDS: tuple[str, ...] = ("car", "van", "truck", "bus", "police_car", "emergency_ambulance")
ANIMAL_IDS: tuple[str, ...] = ("cat", "dog", "bird")

VFX_REGISTRY: tuple[str, ...] = (
    "none",
    "lightning",
    "electricity_arcs",
    "energy_beam",
    "ground_impact",
    "energy_shockwave",
    "aura",
    "wifi_waves",
    "radial_spikes",
    "transformation_flash",
    "smoke",
    "dust",
    "sparks",
    "floating_debris",
    "cartoon_explosion",
    "ground_cracks",
    "magical_particles",
    "speed_lines",
    "glowing_eyes",
    "blackout",
    "lighting_shift",
    "screen_flash",
    "camera_shake",
    "sparkle_pop",
    "confetti_burst",
    "question_mark_pop",
    "exclamation_pop",
    "wifi_bars",
)

CROWD_BEHAVIORS: tuple[str, ...] = (
    "idle",
    "sitting",
    "standing",
    "talking",
    "walking",
    "watching",
    "clapping",
    "cheering",
    "laughing",
    "looking",
    "surprised",
    "fleeing",
)

ANIMATION_LIBRARY: tuple[str, ...] = (
    # Locomotion
    "idle", "walk", "run", "sprint", "sneak", "jump", "land", "turn", "stumble", "crawl", "climb", "fall", "trip", "teleport", "ragdoll",
    # Storytelling & Interactions
    "point", "wave", "explain", "shrug", "nod", "shake_head", "look_around", "look_behind",
    "hold_object", "pick_up_object", "put_down_object", "drop_object", "throw_object",
    "open_door", "close_door", "sit", "stand", "lie_down", "wake_up",
    "use_phone", "read_book", "eat_food", "write", "carry_box", "push_object", "press_button",
    "drive_vehicle", "hold_microphone", "give_object", "shake_hands", "hug", "interact_furniture",
    # Comedy
    "double_take", "dramatic_recoil", "recoil_shock", "stare_disbelief", "slow_turn", "facepalm", "laugh", "awkward_stare", "panic",
    "embarrassment", "anger", "tantrum", "cry", "shock", "confusion", "frustration", "fear",
    "sarcastic_reaction", "celebration", "victory_pose", "dance",
    # Special & Transformation actions
    "levitation", "transformation", "energy_charging", "superpower_activation",
    "dramatic_entrance", "knockback", "stage_performance",
)

ENVIRONMENT_CATALOG: tuple[str, ...] = (
    # Residential
    "suburban_exterior", "living_room", "kitchen", "bedroom", "bathroom", "backyard", "garage",
    # Education
    "classroom", "school_corridor", "school_playground", "school_gymnasium", "school_auditorium", "cafeteria",
    # Commercial
    "supermarket", "restaurant", "shopping_mall", "convenience_store", "parking_lot",
    # Outdoor
    "neighborhood_street", "city_intersection", "park", "forest", "playground",
    # Special
    "theater_stage", "hospital", "police_station", "laboratory", "haunted_house", "underground_facility",
    # Legacy aliases
    "office", "prison", "city_street", "space_station",
)

_SYNONYM_MAP: dict[str, dict[str, str]] = {
    "environment": {
        "hallway": "school_corridor",
        "corridor": "school_corridor",
        "auditorium": "school_auditorium",
        "stage": "theater_stage",
        "house": "suburban_exterior",
        "front_yard": "suburban_exterior",
        "yard": "backyard",
        "street": "neighborhood_street",
        "road": "city_intersection",
        "lab": "laboratory",
        "bunker": "underground_facility",
        "mall": "shopping_mall",
        "store": "convenience_store",
        "gym": "school_gymnasium",
    },
    "transformation": {
        "shadow": "shadow_silhouette",
        "silhouette": "shadow_silhouette",
        "dark": "shadow_silhouette",
        "glow": "glowing_body",
        "glowing": "glowing_body",
        "electric": "electrified",
        "wifi": "electrified",
        "lightning": "electrified",
        "big": "giant",
        "huge": "giant",
        "tiny": "miniature",
        "small": "miniature",
        "fire": "fire_powered",
        "ice": "ice_powered",
        "energy": "energy_powered",
        "dirty": "dirt_damage",
        "magic": "magic_sparkle",
    },
    "vfx": {
        "wifi": "wifi_waves",
        "signal": "wifi_waves",
        "shockwave": "energy_shockwave",
        "beam": "energy_beam",
        "light_beam": "energy_beam",
        "explosion": "cartoon_explosion",
        "cracks": "ground_cracks",
        "debris": "floating_debris",
        "flash": "transformation_flash",
        "sparkles": "magical_particles",
        "star": "sparkle_pop",
        "electricity": "electricity_arcs",
        "electric_aura": "electricity_arcs",
    },
    "expression": {
        "happy": "happy",
        "joy": "happy",
        "surprised": "shocked",
        "terrified": "scared",
        "worried": "scared",
        "mad": "angry",
        "furious": "angry",
        "nervous": "embarrassed",
        "awkward": "embarrassed",
        "deadpan": "blank",
        "bored": "exhausted",
        "tired": "exhausted",
        "dramatic": "exaggerated_comedy",
        "evil_grin": "shadow_grin",
    },
    "prop": {
        "cellphone": "phone",
        "smartphone": "phone",
        "laptop": "tablet",
        "router": "wifi_router",
        "wifi_device": "wifi_router",
        "mic": "microphone",
        "lasagna": "lasagna_tray",
        "popcorn": "popcorn_bucket",
        "pizza": "pizza_box",
        "box": "cardboard_box",
        "paper": "homework_paper",
        "exam": "homework_paper",
        "mower": "lawnmower",
    },
}


class CapabilityRegistry:
    """Single source of truth for VoxelRiot 3.0 creative & technical capabilities."""

    def __init__(self, manifest: AssetManifest | None = None) -> None:
        self.manifest = manifest or AssetManifest()

    def catalog_summary(self) -> dict[str, Any]:
        return {
            "hair_styles": list(HAIR_STYLES),
            "outfits": list(OUTFIT_PRESETS.keys()),
            "accessories": list(ACCESSORY_IDS),
            "expressions": list(EXPRESSION_IDS),
            "transformations": list(TRANSFORMATION_IDS),
            "environments": list(ENVIRONMENT_CATALOG),
            "props": sorted(PROP_CATALOG.keys()),
            "prop_interactions": list(PROP_INTERACTIONS),
            "vehicles": list(VEHICLE_IDS),
            "animals": list(ANIMAL_IDS),
            "vfx": list(VFX_REGISTRY),
            "crowd_behaviors": list(CROWD_BEHAVIORS),
            "animations": list(ANIMATION_LIBRARY),
            "face_decals": {
                "eyes": list(EYE_VARIANTS),
                "brows": list(BROW_VARIANTS),
                "mouths": list(MOUTH_VARIANTS),
                "fx": list(FACE_FX_VARIANTS),
            },
            "manifest_total_assets": self.manifest.total_assets,
        }

    def allowed_values(self, category: str) -> tuple[str, ...]:
        mapping: dict[str, tuple[str, ...]] = {
            "hair": HAIR_STYLES,
            "outfit": tuple(OUTFIT_PRESETS.keys()),
            "accessory": ACCESSORY_IDS,
            "expression": EXPRESSION_IDS,
            "transformation": TRANSFORMATION_IDS,
            "environment": ENVIRONMENT_CATALOG,
            "prop": tuple(PROP_CATALOG.keys()),
            "vehicle": VEHICLE_IDS,
            "animal": ANIMAL_IDS,
            "vfx": VFX_REGISTRY,
            "crowd_behavior": CROWD_BEHAVIORS,
            "animation": ANIMATION_LIBRARY,
        }
        return mapping.get(category, ())

    def resolve_gap(self, category: str, requested: str, default: str | None = None) -> tuple[str, str | None]:
        """Resolve an AI-requested token safely to a verified engine capability.

        Returns `(resolved_id, warning_if_adapted)`.
        """
        raw = str(requested or "").strip().lower().replace(" ", "_").replace("-", "_")
        valid = self.allowed_values(category)
        if not valid:
            return raw, None
        if raw in valid:
            return raw, None

        syns = _SYNONYM_MAP.get(category, {})
        if raw in syns and syns[raw] in valid:
            mapped = syns[raw]
            return mapped, f"Mapped {category} '{requested}' -> '{mapped}'"

        # Fuzzy close match inside registry
        matches = get_close_matches(raw, list(valid), n=1, cutoff=0.55)
        if matches:
            return matches[0], f"Fuzzy-resolved {category} '{requested}' -> '{matches[0]}'"

        fallback = default or valid[0]
        return fallback, f"Asset gap fallback for {category} '{requested}' -> '{fallback}'"

    @classmethod
    def from_manifest_file(cls, manifest_path: Path) -> "CapabilityRegistry":
        return cls(manifest=AssetManifest.load(manifest_path))
