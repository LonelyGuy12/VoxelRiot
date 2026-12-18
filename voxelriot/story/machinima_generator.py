"""VoxelRiot 3.0 Long-Form Machinima Narrative Engine (90-150s Multi-Location Stories)."""

from __future__ import annotations

import json
import random
from typing import Any

from pydantic import BaseModel, Field

from voxelriot.agents.llm import OllamaClient, RoutedLLMClient
from voxelriot.core.config import AppConfig
from voxelriot.story.story_bible import StoryBible
from voxelriot.utils.logging import get_logger


class ScreenplayDraftSchema(BaseModel):
    title: str
    category: str = "school_comedy"
    story_mode: str = "narration_machinima"
    scenes: list[dict[str, Any]] = Field(default_factory=list)


def build_human_wifi_router_screenplay() -> dict[str, Any]:
    """Flagship 90-150s multi-scene stress-test screenplay:
    'The Kid Who Accidentally Became a Human Wi-Fi Router'
    Covers bedroom, kitchen, school corridor, classroom, school auditorium w/ 120-person crowd,
    and suburban exterior with transformations, VFX, props, dialogue, and narration!
    """
    return {
        "title": "The Kid Who Accidentally Became a Human Wi-Fi Router",
        "category": "sci_fi_comedy",
        "story_mode": "narration_machinima",
        "metadata": {
            "hook": "Benny plugged his toaster into an overloaded gold router and started broadcasting full 5G across town.",
            "theme": "human_wifi_router",
        },
        "scenes": [
            {
                "scene_id": "scene_01",
                "title": "Breakfast Wi-Fi Disaster",
                "environment": "kitchen",
                "lighting": "cozy_indoor",
                "time_of_day": "daytime",
                "shots": [
                    {
                        "shot_id": "shot_001",
                        "purpose": "hook_setup",
                        "narration": "Nobody told Benny that taping three Wi-Fi routers to his waffle iron was a terrible morning idea.",
                        "duration_sec": 3.4,
                        "sfx": "notification_ding",
                        "camera": {"type": "medium_wide", "target": "benny"},
                        "characters": [
                            {"id": "benny", "position": [-0.55, 0.0, 0.45], "yaw_deg": 175.0, "animation": "explain", "expression": "happy", "held_prop": "wifi_router"},
                            {"id": "mia", "position": [1.05, 0.0, 0.55], "yaw_deg": 200.0, "animation": "use_phone", "expression": "skeptical", "target_character": "benny"},
                        ],
                    },
                    {
                        "shot_id": "shot_002",
                        "purpose": "inciting_spark",
                        "dialogue_speaker": "mia",
                        "dialogue_text": "Benny, why does that silver toaster sound like an airplane engine?",
                        "duration_sec": 3.2,
                        "sfx": "question_pop",
                        "camera": {"type": "close_up", "target": "mia"},
                        "characters": [
                            {"id": "benny", "position": [-0.55, 0.0, 0.45], "yaw_deg": 165.0, "animation": "press_button", "expression": "smug", "held_prop": "wifi_router"},
                            {"id": "mia", "position": [1.05, 0.0, 0.55], "yaw_deg": 205.0, "animation": "awkward_stare", "expression": "suspicious", "target_character": "benny"},
                        ],
                    },
                    {
                        "shot_id": "shot_003",
                        "purpose": "electric_accident",
                        "narration": "The instant he tapped Turbo Boost, pure lightning shot straight out of his hair!",
                        "duration_sec": 3.4,
                        "lighting": "glitch_neon",
                        "sfx": "electric_crack",
                        "camera": {"type": "crash_zoom", "target": "benny", "shake_intensity": 0.04},
                        "characters": [
                            {"id": "benny", "position": [-0.25, 0.0, 0.45], "yaw_deg": 180.0, "animation": "superpower_activation", "expression": "shocked", "transformation": "electrified", "transform_color": "#38BDF8"},
                            {"id": "mia", "position": [1.25, 0.0, 0.65], "yaw_deg": 205.0, "animation": "recoil_shock", "expression": "scared", "target_character": "benny"},
                        ],
                        "effects": [
                            {"type": "energy_beam", "target": "benny", "start": 0.1, "duration": 3.2, "color": "#38BDF8"},
                            {"type": "lightning", "target": "benny", "start": 0.1, "duration": 3.2, "color": "#E0F2FE"},
                            {"type": "radial_spikes", "target": "benny", "start": 0.1, "duration": 3.2, "color": "#FACC15"},
                            {"type": "ground_cracks", "target": "benny", "start": 0.1, "duration": 3.2},
                            {"type": "transformation_flash", "target": "benny", "start": 0.0, "duration": 0.4, "color": "#FFFFFF"},
                        ],
                    },
                    {
                        "shot_id": "shot_004",
                        "purpose": "aftermath_reveal",
                        "narration": "Suddenly, Benny realized his own ears were broadcasting five-bar fiber speeds.",
                        "duration_sec": 3.2,
                        "sfx": "wifi_connect_chime",
                        "camera": {"type": "close_up", "target": "benny"},
                        "characters": [
                            {"id": "benny", "position": [0.0, 0.0, 0.45], "yaw_deg": 180.0, "animation": "double_take", "expression": "wide_eyed", "transformation": "glowing_body", "transform_color": "#7DD3FC"},
                        ],
                        "effects": [
                            {"type": "wifi_waves", "target": "benny", "start": 0.0, "duration": 3.2, "color": "#22D3EE"},
                            {"type": "sparkle_pop", "target": "benny", "start": 0.2, "duration": 2.5},
                        ],
                    },
                    {
                        "shot_id": "shot_004b",
                        "purpose": "kitchen_fridge_overload",
                        "narration": "Even Mia's leftover lasagna started steaming and downloading a four-gigabyte system update!",
                        "duration_sec": 3.3,
                        "sfx": "notification_ding",
                        "camera": {"type": "close_up", "target": "mia"},
                        "characters": [
                            {"id": "mia", "position": [0.95, 0.0, 0.45], "yaw_deg": 195.0, "animation": "double_take", "expression": "shocked", "held_prop": "lasagna_tray"},
                            {"id": "benny", "position": [-0.85, 0.0, 0.45], "yaw_deg": 165.0, "animation": "embarrassment", "expression": "embarrassed"},
                        ],
                        "effects": [{"type": "sparkle_pop", "target": "mia", "start": 0.1, "duration": 2.5}],
                    },
                    {
                        "shot_id": "shot_004c",
                        "purpose": "benny_runs_for_bus",
                        "dialogue_speaker": "benny",
                        "dialogue_text": "Oops! Gotta sprint before the microwave starts ordering takeout on Mom's card!",
                        "duration_sec": 3.4,
                        "sfx": "whoosh",
                        "camera": {"type": "medium_shot", "target": "benny"},
                        "characters": [
                            {"id": "benny", "position": [0.0, 0.0, 0.4], "yaw_deg": 180.0, "animation": "run", "expression": "panic", "transformation": "electrified"},
                        ],
                        "effects": [{"type": "speed_lines", "target": "benny", "start": 0.0, "duration": 3.2}],
                    },
                    {
                        "shot_id": "shot_008b",
                        "purpose": "cafeteria_bonus_chaos",
                        "environment": "cafeteria",
                        "narration": "Lockers popped open across the wing as free five-bar Wi-Fi flooded the lunchroom.",
                        "duration_sec": 3.3,
                        "sfx": "surprise_boing",
                        "crowd": {"count": 24, "layout": "street_plaza", "behavior": "clapping"},
                        "camera": {"type": "wide_shot", "target": "benny"},
                        "characters": [
                            {"id": "benny", "position": [0.0, 0.0, 0.5], "yaw_deg": 180.0, "animation": "dodge" if False else "trip", "expression": "shocked"},
                            {"id": "maya", "position": [-1.2, 0.0, 0.5], "yaw_deg": 165.0, "animation": "eat_food", "expression": "happy", "held_prop": "sandwich"},
                            {"id": "bob", "position": [1.2, 0.0, 0.5], "yaw_deg": 195.0, "animation": "point", "expression": "smug", "held_prop": "cardboard_box"},
                        ],
                        "effects": [{"type": "wifi_waves", "target": "benny", "start": 0.0, "duration": 3.0}],
                    },
                ],
            },
            {
                "scene_id": "scene_02",
                "title": "Hallway Signal Frenzy",
                "environment": "school_corridor",
                "lighting": "bright_comedy",
                "shots": [
                    {
                        "shot_id": "shot_005",
                        "purpose": "location_arrive",
                        "narration": "By eight A M, every single kid with zero bars hunted Benny through the locker hallway!",
                        "duration_sec": 3.4,
                        "sfx": "whoosh",
                        "crowd": {"count": 18, "layout": "street_plaza", "behavior": "cheering"},
                        "camera": {"type": "wide_shot", "target": "benny"},
                        "characters": [
                            {"id": "benny", "position": [0.0, 0.0, 0.3], "yaw_deg": 180.0, "animation": "walk", "expression": "nervous", "transformation": "electrified"},
                            {"id": "leo", "position": [-1.25, 0.0, 0.6], "yaw_deg": 155.0, "animation": "run", "expression": "excited" if False else "laughing", "held_prop": "phone", "target_character": "benny"},
                            {"id": "maya", "position": [1.25, 0.0, 0.6], "yaw_deg": 205.0, "animation": "wave", "expression": "happy", "held_prop": "phone", "target_character": "benny"},
                        ],
                        "effects": [{"type": "wifi_waves", "target": "benny", "start": 0.0, "duration": 3.4}],
                    },
                    {
                        "shot_id": "shot_006",
                        "purpose": "leo_line",
                        "dialogue_speaker": "leo",
                        "dialogue_text": "Stand still Benny! Zero ping! My rank match finally stopped lagging!",
                        "duration_sec": 3.2,
                        "sfx": "notification_ding",
                        "camera": {"type": "two_shot", "target": "leo", "secondary_character": "benny"},
                        "characters": [
                            {"id": "leo", "position": [-0.95, 0.0, 0.4], "yaw_deg": 135.0, "animation": "use_phone", "expression": "happy", "held_prop": "phone", "target_character": "benny"},
                            {"id": "benny", "position": [0.85, 0.0, 0.4], "yaw_deg": 225.0, "animation": "embarrassment", "expression": "embarrassed", "target_character": "leo"},
                        ],
                        "effects": [{"type": "wifi_waves", "target": "benny", "start": 0.0, "duration": 3.2}],
                    },
                    {
                        "shot_id": "shot_007",
                        "purpose": "bob_scheme",
                        "dialogue_speaker": "bob",
                        "dialogue_text": "Wait a second... three bucks a minute?! We are officially billionaires!",
                        "duration_sec": 3.4,
                        "sfx": "chuckle_pop",
                        "camera": {"type": "close_up", "target": "bob"},
                        "characters": [
                            {"id": "bob", "position": [0.0, 0.0, 0.45], "yaw_deg": 180.0, "animation": "laugh", "expression": "smug", "held_prop": "glow_card"},
                        ],
                        "effects": [{"type": "sparkle_pop", "target": "bob", "start": 0.1, "duration": 2.5}],
                    },
                    {
                        "shot_id": "shot_008",
                        "purpose": "chaos_rush",
                        "narration": "Within five minutes, half the school chased him down the lockers carrying shiny tablets.",
                        "duration_sec": 3.2,
                        "sfx": "footstep",
                        "crowd": {"count": 26, "layout": "street_plaza", "behavior": "fleeing"},
                        "camera": {"type": "overhead_shot", "target": "benny"},
                        "characters": [
                            {"id": "benny", "position": [-0.3, 0.0, 0.5], "yaw_deg": 180.0, "animation": "sprint", "expression": "panic"},
                            {"id": "bob", "position": [0.95, 0.0, 0.2], "yaw_deg": 195.0, "animation": "run", "expression": "happy"},
                            {"id": "maya", "position": [-1.2, 0.0, 0.1], "yaw_deg": 165.0, "animation": "run", "expression": "shocked", "held_prop": "tablet"},
                        ],
                        "effects": [{"type": "speed_lines", "target": "benny", "start": 0.0, "duration": 3.2}],
                    },
                    {
                        "shot_id": "shot_008b",
                        "purpose": "cafeteria_bonus_chaos",
                        "environment": "cafeteria",
                        "narration": "Lockers popped open across the wing as free five-bar Wi-Fi flooded the lunchroom.",
                        "duration_sec": 3.3,
                        "sfx": "surprise_boing",
                        "crowd": {"count": 24, "layout": "street_plaza", "behavior": "clapping"},
                        "camera": {"type": "wide_shot", "target": "benny"},
                        "characters": [
                            {"id": "benny", "position": [0.0, 0.0, 0.5], "yaw_deg": 180.0, "animation": "dodge" if False else "trip", "expression": "shocked"},
                            {"id": "maya", "position": [-1.2, 0.0, 0.5], "yaw_deg": 165.0, "animation": "eat_food", "expression": "happy", "held_prop": "sandwich"},
                            {"id": "bob", "position": [1.2, 0.0, 0.5], "yaw_deg": 195.0, "animation": "point", "expression": "smug", "held_prop": "cardboard_box"},
                        ],
                        "effects": [{"type": "wifi_waves", "target": "benny", "start": 0.0, "duration": 3.0}],
                    },
                ],
            },
            {
                "scene_id": "scene_03",
                "title": "Mr. Block Pulls the Plug",
                "environment": "classroom",
                "lighting": "bright_comedy",
                "shots": [
                    {
                        "shot_id": "shot_009",
                        "purpose": "classroom_hiding",
                        "narration": "Benny dove into fourth-period math hoping nobody in front would notice his glowing forehead.",
                        "duration_sec": 3.3,
                        "sfx": "door_open",
                        "camera": {"type": "medium_wide", "target": "benny"},
                        "characters": [
                            {"id": "benny", "position": [-1.1, 0.0, 0.5], "yaw_deg": 170.0, "animation": "sit", "expression": "scared"},
                            {"id": "mia", "position": [1.1, 0.0, 0.5], "yaw_deg": 195.0, "animation": "write", "expression": "exhausted", "target_character": "benny"},
                        ],
                    },
                    {
                        "shot_id": "shot_010",
                        "purpose": "teacher_fume",
                        "dialogue_speaker": "mr_block",
                        "dialogue_text": "Why are seventeen pizzas and forty streaming tablets connecting to row three?!",
                        "duration_sec": 3.5,
                        "lighting": "dramatic_dim",
                        "sfx": "dramatic_sting",
                        "camera": {"type": "low_angle", "target": "mr_block"},
                        "characters": [
                            {"id": "mr_block", "position": [0.0, 0.0, -0.4], "yaw_deg": 180.0, "animation": "point", "expression": "angry", "transformation": "shadow_silhouette"},
                            {"id": "benny", "position": [-1.1, 0.0, 0.8], "yaw_deg": 180.0, "animation": "shrink" if False else "embarrassment", "expression": "scared"},
                        ],
                        "effects": [{"type": "exclamation_pop", "target": "mr_block", "start": 0.1, "duration": 2.8}],
                    },
                    {
                        "shot_id": "shot_011",
                        "purpose": "science_teacher_arrives",
                        "dialogue_speaker": "ms_pixel",
                        "dialogue_text": "Wait don't ground him! His hair signal just hit nine thousand megabits!",
                        "duration_sec": 3.3,
                        "sfx": "surprise_boing",
                        "camera": {"type": "close_up", "target": "ms_pixel"},
                        "characters": [
                            {"id": "ms_pixel", "position": [0.8, 0.0, 0.3], "yaw_deg": 190.0, "animation": "double_take", "expression": "exaggerated_comedy", "held_prop": "tablet"},
                            {"id": "mr_block", "position": [-1.0, 0.0, 0.1], "yaw_deg": 150.0, "animation": "stare_disbelief", "expression": "confused"},
                        ],
                    },
                    {
                        "shot_id": "shot_012",
                        "purpose": "glitch_sabotage",
                        "dialogue_speaker": "glitch",
                        "dialogue_text": "Cute signal kid... let's unlock unlimited cosmic bandwidth.",
                        "duration_sec": 3.2,
                        "lighting": "glitch_neon",
                        "sfx": "glitch_zap",
                        "camera": {"type": "dutch_angle", "target": "glitch", "dutch_deg": 10.0},
                        "characters": [
                            {"id": "glitch", "position": [0.0, 0.0, 0.2], "yaw_deg": 180.0, "animation": "teleport", "expression": "smug", "transformation": "energy_powered", "transform_color": "#A855F7"},
                            {"id": "benny", "position": [-1.2, 0.0, 0.6], "yaw_deg": 165.0, "animation": "panic", "expression": "shocked"},
                        ],
                        "effects": [
                            {"type": "electricity_arcs", "target": "glitch", "start": 0.0, "duration": 3.0, "color": "#22D3EE"},
                            {"type": "blackout", "target": "glitch", "start": 0.2, "duration": 1.6},
                        ],
                    },
                    {
                        "shot_id": "shot_012b",
                        "purpose": "mr_block_float_gag",
                        "narration": "Before Benny could unplug himself, Glitch teleported the router frequency straight through the ceiling!",
                        "duration_sec": 3.4,
                        "sfx": "falling_whistle",
                        "camera": {"type": "medium_shot", "target": "mr_block"},
                        "characters": [
                            {"id": "mr_block", "position": [-0.8, 0.0, 0.4], "yaw_deg": 170.0, "animation": "levitation", "expression": "shocked"},
                            {"id": "benny", "position": [0.9, 0.0, 0.4], "yaw_deg": 190.0, "animation": "panic", "expression": "scared", "transformation": "electrified"},
                        ],
                        "effects": [{"type": "energy_shockwave", "target": "mr_block", "start": 0.1, "duration": 2.6}],
                    },
                ],
            },
            {
                "scene_id": "scene_04",
                "title": "Emergency Auditorium Blackout",
                "environment": "school_auditorium",
                "lighting": "dramatic_confrontation",
                "shots": [
                    {
                        "shot_id": "shot_013",
                        "purpose": "assembly_crowd",
                        "narration": "Principal Cube immediately called an emergency assembly as the entire town's Wi-Fi died.",
                        "duration_sec": 3.5,
                        "sfx": "crowd_gasp",
                        "crowd": {"count": 120, "layout": "auditorium", "behavior": "surprised"},
                        "camera": {"type": "wide_shot", "target": "principal_cube"},
                        "characters": [
                            {"id": "principal_cube", "position": [0.0, 0.42, -2.5], "yaw_deg": 180.0, "animation": "hold_microphone", "expression": "panic", "held_prop": "microphone"},
                            {"id": "benny", "position": [-1.0, 0.0, 0.45], "yaw_deg": 170.0, "animation": "look_around", "expression": "nervous" if False else "embarrassed"},
                            {"id": "bob", "position": [1.0, 0.0, 0.45], "yaw_deg": 190.0, "animation": "facepalm", "expression": "scared"},
                        ],
                    },
                    {
                        "shot_id": "shot_014",
                        "purpose": "principal_plea",
                        "dialogue_speaker": "principal_cube",
                        "dialogue_text": "My baking tutorial froze halfway! Someone turn this child's router back ON!",
                        "duration_sec": 3.4,
                        "sfx": "dramatic_sting",
                        "crowd": {"count": 120, "layout": "auditorium", "behavior": "looking"},
                        "camera": {"type": "medium_shot", "target": "principal_cube"},
                        "characters": [
                            {"id": "principal_cube", "position": [0.0, 0.42, -2.5], "yaw_deg": 180.0, "animation": "panic", "expression": "crying", "held_prop": "microphone"},
                        ],
                    },
                    {
                        "shot_id": "shot_015",
                        "purpose": "coach_threat",
                        "dialogue_speaker": "coach_brick",
                        "dialogue_text": "Make room! Nobody disconnects my workout playlist on dodgeball Friday!",
                        "duration_sec": 3.2,
                        "sfx": "cartoon_impact",
                        "crowd": {"count": 120, "layout": "auditorium", "behavior": "surprised"},
                        "camera": {"type": "close_up", "target": "coach_brick"},
                        "characters": [
                            {"id": "coach_brick", "position": [0.0, 0.0, 0.4], "yaw_deg": 180.0, "animation": "anger", "expression": "angry"},
                        ],
                    },
                    {
                        "shot_id": "shot_016",
                        "purpose": "superpower_surge",
                        "narration": "Facing two hundred glaring phones, Benny took one massive breath and let the mega-signal rip!",
                        "duration_sec": 3.8,
                        "lighting": "glitch_neon",
                        "sfx": "power_up_charge",
                        "crowd": {"count": 120, "layout": "auditorium", "behavior": "cheering"},
                        "camera": {"type": "orbit_shot", "target": "benny", "shake_intensity": 0.05},
                        "characters": [
                            {"id": "benny", "position": [0.0, 0.0, 0.3], "yaw_deg": 180.0, "animation": "levitation", "expression": "exaggerated_comedy", "transformation": "glowing_body", "transform_color": "#FDE047"},
                        ],
                        "effects": [
                            {"type": "energy_beam", "target": "benny", "start": 0.1, "duration": 3.6, "color": "#FACC15"},
                            {"type": "radial_spikes", "target": "benny", "start": 0.1, "duration": 3.6, "color": "#F97316"},
                            {"type": "lightning", "target": "benny", "start": 0.1, "duration": 3.6, "color": "#38BDF8"},
                            {"type": "floating_debris", "target": "benny", "start": 0.1, "duration": 3.6},
                            {"type": "ground_cracks", "target": "benny", "start": 0.2, "duration": 3.5},
                            {"type": "energy_shockwave", "target": "benny", "start": 0.4, "duration": 3.2, "color": "#22D3EE"},
                        ],
                    },
                    {
                        "shot_id": "shot_017",
                        "purpose": "crowd_celebration",
                        "narration": "Every screen lit back up at blazing speed as the auditorium erupted into cheers!",
                        "duration_sec": 3.2,
                        "lighting": "bright_comedy",
                        "sfx": "crowd_cheer",
                        "crowd": {"count": 120, "layout": "auditorium", "behavior": "cheering"},
                        "camera": {"type": "wide_shot", "target": "maya"},
                        "characters": [
                            {"id": "maya", "position": [-1.25, 0.0, 0.4], "yaw_deg": 170.0, "animation": "victory_pose", "expression": "laughing", "held_prop": "phone"},
                            {"id": "leo", "position": [1.25, 0.0, 0.4], "yaw_deg": 195.0, "animation": "celebration", "expression": "happy", "held_prop": "phone"},
                            {"id": "benny", "position": [0.0, 0.0, 0.1], "yaw_deg": 180.0, "animation": "dance", "expression": "happy"},
                        ],
                        "effects": [{"type": "confetti_burst", "target": "benny", "start": 0.0, "duration": 3.2}],
                    },
                    {
                        "shot_id": "shot_017b",
                        "purpose": "principal_award_joke",
                        "dialogue_speaker": "principal_cube",
                        "dialogue_text": "Forget the honor roll! Make this glowing child Chief Fiber Officer immediately!",
                        "duration_sec": 3.6,
                        "sfx": "crowd_clap",
                        "crowd": {"count": 120, "layout": "auditorium", "behavior": "clapping"},
                        "camera": {"type": "medium_wide", "target": "principal_cube", "secondary_character": "benny"},
                        "characters": [
                            {"id": "principal_cube", "position": [-0.85, 0.42, -2.5], "yaw_deg": 165.0, "animation": "celebration", "expression": "happy", "held_prop": "trophy"},
                            {"id": "benny", "position": [0.85, 0.0, 0.4], "yaw_deg": 190.0, "animation": "shrug", "expression": "embarrassed", "transformation": "glowing_body"},
                        ],
                        "effects": [{"type": "confetti_burst", "target": "benny", "start": 0.0, "duration": 3.0}],
                    },
                ],
            },
            {
                "scene_id": "scene_05",
                "title": "The Final Twist on Maple Street",
                "environment": "suburban_exterior",
                "lighting": "nighttime",
                "time_of_day": "nighttime",
                "shots": [
                    {
                        "shot_id": "shot_018",
                        "purpose": "evening_cooldown",
                        "narration": "Exhausted after powering the whole city's homework, Benny finally shuffled back home that night.",
                        "duration_sec": 3.4,
                        "sfx": "outdoor_wind",
                        "vehicles": [{"vehicle_id": "car", "color": "#2563EB", "position": [2.9, 0.0, 2.3], "yaw_deg": -88.0}],
                        "animals": [{"animal_id": "dog", "position": [-1.6, 0.0, 1.3], "yaw_deg": 165.0, "animation": "walk"}],
                        "camera": {"type": "medium_wide", "target": "benny"},
                        "characters": [
                            {"id": "benny", "position": [0.0, 0.0, 0.7], "yaw_deg": 180.0, "animation": "walk", "expression": "exhausted", "transformation": "dirt_damage"},
                        ],
                    },
                    {
                        "shot_id": "shot_019",
                        "purpose": "shadow_knock",
                        "dialogue_speaker": "bob",
                        "dialogue_text": "Hey buddy... remember that password I sold to forty neighborhood dogs?",
                        "duration_sec": 3.2,
                        "sfx": "creaky_door",
                        "camera": {"type": "two_shot", "target": "bob", "secondary_character": "benny"},
                        "characters": [
                            {"id": "bob", "position": [-1.05, 0.0, 0.75], "yaw_deg": 145.0, "animation": "sneak", "expression": "shadow_grin", "transformation": "shadow_silhouette", "target_character": "benny"},
                            {"id": "benny", "position": [0.9, 0.0, 0.75], "yaw_deg": 215.0, "animation": "double_take", "expression": "confused", "target_character": "bob"},
                        ],
                    },
                    {
                        "shot_id": "shot_020",
                        "purpose": "giant_twist_punchline",
                        "narration": "Turns out tomorrow morning, Bob wired him up to an entire cruise ship!",
                        "duration_sec": 3.6,
                        "sfx": "cartoon_explosion",
                        "vehicles": [
                            {"vehicle_id": "police_car", "position": [-2.9, 0.0, 2.2], "yaw_deg": 78.0},
                            {"vehicle_id": "van", "color": "#15803D", "position": [2.9, 0.0, 2.2], "yaw_deg": -78.0},
                        ],
                        "camera": {"type": "wide_shot", "target": "benny", "shake_intensity": 0.05},
                        "characters": [
                            {"id": "benny", "position": [0.0, 0.0, 0.5], "yaw_deg": 180.0, "animation": "panic", "expression": "shocked", "transformation": "giant"},
                            {"id": "mia", "position": [1.55, 0.0, 1.1], "yaw_deg": 200.0, "animation": "facepalm", "expression": "sarcastic", "target_character": "benny"},
                        ],
                        "effects": [
                            {"type": "wifi_waves", "target": "benny", "start": 0.1, "duration": 3.4},
                            {"type": "cartoon_explosion", "target": "benny", "start": 0.2, "duration": 1.6},
                            {"type": "lightning", "target": "benny", "start": 0.1, "duration": 3.2},
                        ],
                    },
                    {
                        "shot_id": "shot_021",
                        "purpose": "final_stinger",
                        "dialogue_speaker": "mia",
                        "dialogue_text": "Look on the bright side, Benny... at least we never pay an internet bill again.",
                        "duration_sec": 3.5,
                        "sfx": "dramatic_sting",
                        "camera": {"type": "close_up", "target": "mia"},
                        "characters": [
                            {"id": "mia", "position": [0.65, 0.0, 0.8], "yaw_deg": 180.0, "animation": "sarcastic_reaction", "expression": "smug"},
                            {"id": "benny", "position": [-0.95, 0.0, 0.5], "yaw_deg": 165.0, "animation": "ragdoll", "expression": "shocked", "transformation": "electrified"},
                        ],
                        "effects": [{"type": "sparkle_pop", "target": "mia", "start": 0.2, "duration": 2.5}],
                    },
                ],
            },
        ],
    }


def expand_short_script_to_machinima(
    title: str,
    category: str,
    environment: str,
    characters: list[str],
    beats: list[dict[str, Any]],
    target_min_sec: float = 90.0,
) -> dict[str, Any]:
    """Convert any linear comedy script into a multi-scene V3 storyboard targeting fast cuts."""
    envs_pool = [environment, "school_corridor", "school_auditorium", "kitchen", "suburban_exterior"]
    shots: list[dict[str, Any]] = []
    scenes: list[dict[str, Any]] = []

    shots_per_scene = max(3, len(beats) // 3 or 3)
    for idx, beat in enumerate(beats):
        c_id = str(beat.get("character", characters[0] if characters else "benny"))
        t_id = str(beat.get("target_character", characters[1] if len(characters) > 1 else ""))
        shots.append(
            {
                "shot_id": f"shot_{idx+1:03d}",
                "purpose": "story_beat",
                "narration": str(beat.get("narration", "")),
                "dialogue_speaker": "" if beat.get("narration") else c_id,
                "dialogue_text": str(beat.get("dialogue", "")),
                "duration_sec": 3.2,
                "sfx": str(beat.get("sound", "whoosh")),
                "lighting": str(beat.get("lighting", "bright_comedy")),
                "camera": {"type": str(beat.get("camera", "medium_wide")), "target": c_id, "secondary_character": t_id},
                "characters": [
                    {
                        "id": cid,
                        "position": [[-1.05, 0.0, 0.45], [0.0, 0.0, 0.35], [1.05, 0.0, 0.45]][ci % 3],
                        "yaw_deg": 180.0,
                        "animation": str(beat.get("animation", "explain")) if cid == c_id else str(beat.get("listener_gesture", "awkward_stare")),
                        "expression": str(beat.get("expression", "happy")) if cid == c_id else str(beat.get("listener_expression", "confused")),
                        "transformation": str(beat.get("transformation", "none")) if cid == c_id else "none",
                        "held_prop": str(beat.get("held_prop", "")) if cid == c_id else "",
                        "target_character": t_id if cid == c_id else c_id,
                    }
                    for ci, cid in enumerate(characters[:3])
                ],
                "effects": (
                    [{"type": str(beat.get("vfx")), "target": c_id, "start": 0.1, "duration": 2.4}]
                    if beat.get("vfx") and beat.get("vfx") != "none"
                    else []
                ),
            }
        )

    for s_idx in range(0, len(shots), shots_per_scene):
        chunk = shots[s_idx : s_idx + shots_per_scene]
        env_i = envs_pool[(s_idx // shots_per_scene) % len(envs_pool)]
        scenes.append(
            {
                "scene_id": f"scene_{len(scenes)+1:02d}",
                "title": f"Act {len(scenes)+1}",
                "environment": env_i,
                "lighting": "bright_comedy",
                "shots": chunk,
            }
        )

    return {
        "title": title,
        "category": category,
        "story_mode": "hybrid",
        "scenes": scenes,
    }


class MachinimaStoryEngine:
    """Generates multi-scene 90-150s storyboards with StoryBible continuity and offline fallback."""

    def __init__(self, cfg: AppConfig, story_bible: StoryBible | None = None) -> None:
        self.cfg = cfg
        self.bible = story_bible or StoryBible()
        self.logger = get_logger("voxelriot.machinima_story")

    def generate_screenplay(
        self,
        llm: RoutedLLMClient | OllamaClient | None = None,
        theme_hint: str | None = None,
        seed: int = 42,
    ) -> dict[str, Any]:
        """Generate a rich 20-35 shot multi-location machinima screenplay."""
        if theme_hint and ("wi-fi" in theme_hint.lower() or "wifi" in theme_hint.lower()):
            return build_human_wifi_router_screenplay()

        if llm is None:
            return build_human_wifi_router_screenplay()

        bible_ctx = self.bible.context_prompt_block()
        topic = theme_hint or "An ordinary school gadget malfunction accidentally gives Benny absurd comic powers."
        prompt = (
            f"{bible_ctx}\n"
            f"TASK: Write a 15-24 shot fast-cut Roblox-style animated machinima comedy screenplay (~60-110s total) "
            f"split across 4-5 SCENES (different environments like bedroom, kitchen, school_corridor, classroom, school_auditorium, suburban_exterior).\n"
            f"TOPIC: {topic}\n"
            f"RULES:\n"
            "- Prioritize lively visual action, comic transformations (shadow_silhouette, glowing_body, electrified, giant), VFX, props, and punchy 1-sentence narration OR character dialogue.\n"
            "- Every shot must have non-idle animations and varied expressions.\n"
            "Return JSON ONLY with keys: title, category, story_mode, scenes ([{scene_id, title, environment, lighting, shots: [{shot_id, purpose, narration, dialogue_speaker, dialogue_text, duration_sec, sfx, camera: {type, target}, characters: [{id, animation, expression, transformation, held_prop}], effects: [{type, target, start, duration}]}]}])."
        )
        try:
            parsed, _label, _lat = llm.generate_structured(
                system_prompt="You are a master Roblox comedy machinima showrunner returning clean JSON only.",
                user_prompt=prompt,
                schema_cls=ScreenplayDraftSchema,
                max_tokens=2800,
            )
            raw = parsed.model_dump()
            if raw.get("scenes"):
                return raw
        except Exception as exc:
            self.logger.warning("LLM screenplay generation failed (%s); falling back to deterministic machinima screenplay", exc)

        return build_human_wifi_router_screenplay()
