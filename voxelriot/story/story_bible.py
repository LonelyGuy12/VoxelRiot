"""Persistent VoxelRiot Story Bible for cross-episode continuity and creative memory."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class CharacterContinuityEntry(BaseModel):
    character_id: str
    display_name: str
    signature_trait: str
    outfit_preset: str
    running_gag: str
    relationships: dict[str, str] = Field(default_factory=dict)
    notable_events: list[str] = Field(default_factory=list)


class LocationContinuityEntry(BaseModel):
    environment_id: str
    display_name: str
    canonical_seed: int = 42
    visual_notes: str = ""


class EpisodeHistorySummary(BaseModel):
    episode_id: str
    title: str
    category: str
    summary: str
    environments: list[str] = Field(default_factory=list)
    characters: list[str] = Field(default_factory=list)
    transformations_used: list[str] = Field(default_factory=list)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class StoryBible(BaseModel):
    """Persistent studio bible keeping characters, locations, rules, and lore coherent across episodes."""

    universe_name: str = "Blockville Universe"
    channel_name: str = "Blockheads.exe"
    established_rules: list[str] = Field(
        default_factory=lambda: [
            "Benny touches cursed school electronics at least once a week.",
            "Bob's 'foolproof shortcuts' trigger chain-reaction chaos.",
            "Mia only looks up from her phone right after disaster hits.",
            "Mr. Block treats mild technological inconveniences like international emergencies.",
            "Glitch treats hallways, gravity, and school Wi-Fi as optional suggestions.",
            "Blockville Academy auditorium seats stay packed for every ridiculous talent show or incident.",
        ]
    )
    characters: dict[str, CharacterContinuityEntry] = Field(
        default_factory=lambda: {
            "benny": CharacterContinuityEntry(
                character_id="benny",
                display_name="Benny",
                signature_trait="Impulsive, bright-eyed, magnet for absurd accidents",
                outfit_preset="hoodie_blue",
                running_gag="Accepts suspicious challenges immediately",
            ),
            "bob": CharacterContinuityEntry(
                character_id="bob",
                display_name="Bob",
                signature_trait="Overconfident disaster architect",
                outfit_preset="jacket_olive",
                running_gag="Blames 'minor calibration issues' while alarms blare",
            ),
            "mia": CharacterContinuityEntry(
                character_id="mia",
                display_name="Mia",
                signature_trait="Deadpan genius with dry remarks",
                outfit_preset="hoodie_lavender",
                running_gag="Records the disaster cleanly before intervening",
            ),
            "mr_block": CharacterContinuityEntry(
                character_id="mr_block",
                display_name="Mr. Block",
                signature_trait="Red-tie disciplinarian on the edge of combustion",
                outfit_preset="suit_charcoal",
                running_gag="Threatens detention inside burning/floating rooms",
            ),
            "glitch": CharacterContinuityEntry(
                character_id="glitch",
                display_name="Glitch",
                signature_trait="Supernatural tech-gremlin with hovering neon crown",
                outfit_preset="cyber_cyan",
                running_gag="Teleports directly into serious conversations",
            ),
        }
    )
    locations: dict[str, LocationContinuityEntry] = Field(
        default_factory=lambda: {
            "bedroom": LocationContinuityEntry(environment_id="bedroom", display_name="Benny's Bedroom", canonical_seed=101, visual_notes="Blue rug, bed, glowing RGB PC desk"),
            "classroom": LocationContinuityEntry(environment_id="classroom", display_name="Room 404 Classroom", canonical_seed=202, visual_notes="Chalkboard, Wi-Fi poster, mint wainscoting"),
            "school_corridor": LocationContinuityEntry(environment_id="school_corridor", display_name="Main Locker Hallway", canonical_seed=303, visual_notes="Teal locker bank and trophy display"),
            "school_auditorium": LocationContinuityEntry(environment_id="school_auditorium", display_name="Blockville Academy Auditorium", canonical_seed=404, visual_notes="Crimson diamond carpet, glowing star stage, packed tiered seating"),
            "kitchen": LocationContinuityEntry(environment_id="kitchen", display_name="Family Kitchen", canonical_seed=505, visual_notes="Teal shaker cabinets, diamond wallpaper, island counter"),
            "suburban_exterior": LocationContinuityEntry(environment_id="suburban_exterior", display_name="Maple Block Street House", canonical_seed=606, visual_notes="Two-story tan siding home, picket fence, glowing amber windows"),
        }
    )
    running_jokes: list[str] = Field(
        default_factory=lambda: [
            "Zero-bar Wi-Fi causing instant hallway panic",
            "Suspicious glow effects ignored until the roof shakes",
            "Principal Cube turning chaos into a mandatory school assembly",
        ]
    )
    episode_history: list[EpisodeHistorySummary] = Field(default_factory=list)

    def canonical_seed_for(self, env_id: str) -> int:
        if env_id in self.locations:
            return self.locations[env_id].canonical_seed
        return (sum(ord(c) for c in env_id) * 31) % 10000 + 100

    def context_prompt_block(self, limit_episodes: int = 5) -> str:
        rules = "\n".join(f"- {r}" for r in self.established_rules[:5])
        recent = self.episode_history[-limit_episodes:]
        hist_str = "\n".join(f"- {e.title} ({e.category}): {e.summary}" for e in recent) or "- None yet."
        return (
            f"UNIVERSE: {self.universe_name} ({self.channel_name})\n"
            f"WORLD RULES:\n{rules}\n"
            f"RECENT EPISODE HISTORY (do not repeat):\n{hist_str}\n"
        )

    def record_episode(self, summary: EpisodeHistorySummary, bible_path: Path | None = None) -> None:
        self.episode_history.append(summary)
        self.episode_history = self.episode_history[-40:]
        if bible_path is not None:
            self.save(bible_path)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "StoryBible":
        if not path.exists():
            bible = cls()
            bible.save(path)
            return bible
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
