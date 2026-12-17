"""VoxelRiot 2.0 Writers' Room: comedy ideation, punch-up, cinematography, sound & continuity."""

from __future__ import annotations

import time

from voxelriot.agents.llm import RoutedLLMClient
from voxelriot.agents.models import (
    ComedyScript,
    ConceptBatch,
    StoryConcept,
    StoryboardPlan,
    TrendReport,
)
from voxelriot.agents.sanitization import contains_blocked_terms
from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.timeline.schema import (
    ANIMATION_IDS,
    CAMERA_SHOTS,
    DURATION_PRESETS,
    EXPRESSION_IDS,
    LIGHTING_PRESETS,
    SFX_IDS,
    STORY_CATEGORIES,
    STYLE_PRESETS,
    TRANSITION_IDS,
    VFX_IDS,
    EpisodeDraftTimeline,
    ListenerReactionDraft,
    TimelineEventDraft,
)


def _target_beats_for_preset(preset: str) -> tuple[int, int, str]:
    if preset == "micro":
        return 5, 6, "15-25 seconds (5-6 snappy beats)"
    if preset == "extended":
        return 11, 15, "60-95 seconds (11-15 escalating story beats)"
    return 7, 10, "30-50 seconds (7-10 fast comedic beats)"


class HeadWriterAgent:
    """Writers' Room Lead: pitches varied original character-driven comedy concepts."""

    def __init__(self, cfg: AppConfig, repo: Repository, llm: RoutedLLMClient) -> None:
        self.cfg = cfg
        self.repo = repo
        self.llm = llm

    def pitch_concepts(
        self,
        trends: TrendReport,
        analytics_guidance: str,
        seed: int,
        duration_preset: str = "standard",
        category_hint: str | None = None,
        environment_hint: str | None = None,
    ) -> ConceptBatch:
        char_summary = "\n".join(
            f"- {cid} ({c.display_name}, {c.role}): {c.personality} Relationships: {c.relationships}"
            for cid, c in self.cfg.characters.items()
        )
        env_list = ", ".join(self.cfg.environments.keys())
        min_s, max_s = DURATION_PRESETS.get(duration_preset, (30, 60))

        system_prompt = (
            "You are Head Writer for VoxelRiot (channel Blockheads.exe). "
            "Pitch 3 genuinely funny, character-driven 3D animated comedy concepts (NOT narrator summaries!). "
            "Each episode must revolve around sharp character banter, a clear visual gag, escalating misunderstanding, "
            "a callback/running joke, and a crisp comedic punchline. "
            "NEVER copy creators, NEVER mention Roblox, Robux, or real people. Output ONLY valid JSON."
        )
        user_prompt = (
            f"Cast & Relationships:\n{char_summary}\n\n"
            f"Allowed environments: {env_list}\n"
            f"Allowed categories: {', '.join(STORY_CATEGORIES)}\n"
            f"Duration target: {min_s}-{max_s}s ({duration_preset} preset)\n"
            + (f"Mandatory category focus: {category_hint}\n" if category_hint else "")
            + (f"Preferred environment: {environment_hint}\n" if environment_hint else "")
            + f"Trend inspiration (do not copy): {trends.trending_topics}\n"
            f"Analytics insights: {analytics_guidance}\n"
            f"Random variation seed: {seed}\n\n"
            "Return 3 distinct Concept objects in `concepts`, each using 2-3 characters with strong interplay."
        )
        batch, model_label, ms = self.llm.generate_structured(
            system_prompt, user_prompt, ConceptBatch, agent_name="head_writer"
        )
        self.repo.log_agent_execution(
            agent_name="HeadWriter",
            stage="writers_room_ideation",
            model_name=model_label,
            duration_ms=ms,
            success=True,
            summary=f"pitched {len(batch.concepts)} concepts ({duration_preset})",
        )
        return batch


class ComedyWriterAgent:
    """Writes character dialogue, escalating visual comedy, and listener reaction beats."""

    def __init__(self, cfg: AppConfig, repo: Repository, llm: RoutedLLMClient) -> None:
        self.cfg = cfg
        self.repo = repo
        self.llm = llm

    def write_script(
        self,
        concept: StoryConcept,
        duration_preset: str = "standard",
        revision_feedback: str = "",
    ) -> ComedyScript:
        b_min, b_max, desc = _target_beats_for_preset(duration_preset)
        cast_info = "\n".join(
            f"- {cid}: {self.cfg.characters[cid].personality} | Traits: {', '.join(self.cfg.characters[cid].behavior_traits)}"
            for cid in concept.characters
            if cid in self.cfg.characters
        )
        system_prompt = (
            "You are Comedy & Dialogue Specialist for Blockheads.exe. Write an entertaining animated comedy script. "
            "Rules:\n"
            "1. Beat 0 MUST hook viewers visually and verbally within 2 seconds.\n"
            "2. Dialogue must sound natural, fast, expressive, and visual — NEVER write stage directions inside `dialogue`.\n"
            "3. Zero narrator voiceover; tell the whole joke through character conflict, misunderstandings, and slapstick.\n"
            "4. Specify `listener_expression` and `listener_gesture` when non-speaking cast react on camera!\n"
            "5. End on a hilarious climax / twist punchline (not a generic fade out).\n"
            f"Allowed animations: {', '.join(ANIMATION_IDS)}.\n"
            f"Allowed expressions: {', '.join(EXPRESSION_IDS)}.\n"
            f"Allowed cameras: {', '.join(CAMERA_SHOTS)}.\n"
            f"Allowed sounds: {', '.join(SFX_IDS)}.\n"
            f"Allowed vfx: {', '.join(VFX_IDS)}.\n"
            f"Allowed lighting: {', '.join(LIGHTING_PRESETS)}."
        )
        user_prompt = (
            f"Concept: {concept.model_dump_json(indent=2)}\n"
            f"Cast:\n{cast_info}\n"
            f"Target pacing: {desc}\n"
            f"Recommended style_preset: {'spooky_cartoons' if 'horror' in concept.category or concept.environment == 'haunted_house' else 'cartoon_comedy'}\n"
            + (f"\nIMPORTANT REVISION NOTES:\n{revision_feedback}\n" if revision_feedback else "")
            + f"Write {b_min} to {b_max} beats in `beats`. Include a clear `running_gag` and varied actions/expressions."
        )
        script, model_label, ms = self.llm.generate_structured(
            system_prompt, user_prompt, ComedyScript, agent_name="comedy_writer"
        )
        # Ensure cast consistency
        valid_cast = [c for c in script.characters if c in self.cfg.characters]
        if len(valid_cast) < 2:
            valid_cast = [c for c in concept.characters if c in self.cfg.characters] or ["benny", "bob"]
        script.characters = valid_cast
        script.duration_preset = duration_preset
        if script.environment not in self.cfg.environments:
            script.environment = concept.environment if concept.environment in self.cfg.environments else "classroom"

        self.repo.log_agent_execution(
            agent_name="ComedyWriter",
            stage="writers_room_script",
            model_name=model_label,
            duration_ms=ms,
            success=True,
            summary=f"beats={len(script.beats)} title='{script.title}'",
        )
        return script


class CinematographerDirectorAgent:
    """Cinematographer + Sound Director + Continuity Supervisor generating a polished DraftTimeline."""

    def __init__(self, cfg: AppConfig, repo: Repository, llm: RoutedLLMClient | None = None) -> None:
        self.cfg = cfg
        self.repo = repo
        self.llm = llm

    def build_storyboard_and_timeline(
        self,
        script: ComedyScript,
        episode_id: str,
        seed: int,
    ) -> EpisodeDraftTimeline:
        t0 = time.monotonic()
        cast = [c for c in script.characters if c in self.cfg.characters]
        if len(cast) < 2:
            cast = ["benny", "bob"]
        env_id = script.environment if script.environment in self.cfg.environments else "classroom"

        sb_plan: StoryboardPlan | None = None
        if self.llm is not None:
            try:
                system_prompt = (
                    "You are Cinematographer & Sound Director for Blockheads.exe. Plan cohesive camera framing "
                    "(establishing_shot -> two_shot / medium_shot -> close_up / over_the_shoulder / reaction_shot -> "
                    "push_in / crash_zoom / wide_shot climax), avoid repetitive identical adjacent shots, keep screen direction "
                    "coherent, and pair punchlines with appropriate comedic SFX or lighting shifts."
                )
                sb_plan, model_label, ms = self.llm.generate_structured(
                    system_prompt,
                    f"Create a shot plan for {len(script.beats)} script beats:\n{script.model_dump_json(indent=2)}",
                    StoryboardPlan,
                    agent_name="cinematographer",
                )
                self.repo.log_agent_execution(
                    agent_name="Cinematographer",
                    stage="storyboarding",
                    model_name=model_label,
                    duration_ms=ms,
                    success=True,
                    episode_id=episode_id,
                    summary=f"planned {len(sb_plan.shots)} shots",
                )
            except Exception:
                sb_plan = None

        style_preset = (
            sb_plan.style_preset
            if sb_plan and sb_plan.style_preset in STYLE_PRESETS
            else (
                script.style_preset
                if script.style_preset in STYLE_PRESETS
                else ("spooky_cartoons" if "horror" in script.category or env_id == "haunted_house" else "cartoon_comedy")
            )
        )

        # Continuity Supervisor pass: ensure non-repetitive shot sequencing, valid targets, & listener reactions
        shot_map = {s.beat_index: s for s in (sb_plan.shots if sb_plan else [])}
        events: list[TimelineEventDraft] = []
        t_cursor = 0.0
        prev_cam: str | None = None
        shot_rotation = ["two_shot", "medium_shot", "over_the_shoulder", "close_up", "reaction_shot", "push_in"]

        for idx, beat in enumerate(script.beats):
            actor = beat.character if beat.character in cast else cast[idx % len(cast)]
            other = (
                beat.target_character
                if beat.target_character in cast and beat.target_character != actor
                else next((c for c in cast if c != actor), None)
            )
            sb_shot = shot_map.get(idx)

            anim = beat.animation if beat.animation in ANIMATION_IDS else "conversation_gesture"
            expr = beat.expression if beat.expression in EXPRESSION_IDS else "neutral"

            raw_cam = (
                sb_shot.shot_type
                if sb_shot and sb_shot.shot_type in CAMERA_SHOTS
                else (beat.camera if beat.camera in CAMERA_SHOTS else "medium_shot")
            )
            if idx == 0:
                cam = "establishing_shot" if len(script.beats) >= 6 else "wide_shot"
            elif idx == len(script.beats) - 1 and anim in {"ragdoll", "fall", "celebration", "victory_dance"}:
                cam = "wide_shot"
            elif raw_cam == prev_cam:
                cam = shot_rotation[idx % len(shot_rotation)]
                if cam == prev_cam:
                    cam = shot_rotation[(idx + 1) % len(shot_rotation)]
            else:
                cam = raw_cam
            prev_cam = cam

            cam_target = (
                sb_shot.camera_target
                if sb_shot and sb_shot.camera_target in cast
                else (other if cam == "reaction_shot" and other else actor)
            )
            trans = (
                sb_shot.transition
                if sb_shot and sb_shot.transition in TRANSITION_IDS
                else ("whip_pan" if cam in {"reaction_shot", "crash_zoom"} and idx > 1 else "cut")
            )
            snd = (
                sb_shot.sound_cue
                if sb_shot and sb_shot.sound_cue in SFX_IDS
                else (beat.sound if beat.sound in SFX_IDS else None)
            )
            vfx = beat.vfx if beat.vfx in VFX_IDS else None
            light = (
                sb_shot.lighting_preset
                if sb_shot and sb_shot.lighting_preset in LIGHTING_PRESETS
                else (beat.lighting if beat.lighting in LIGHTING_PRESETS else None)
            )
            if env_id == "haunted_house" and light is None and idx == 0:
                light = "horror_comedy"

            listener_reactions: list[ListenerReactionDraft] = []
            if other:
                l_expr = beat.listener_expression if beat.listener_expression in EXPRESSION_IDS else (
                    "shock" if expr in {"angry", "panic"} else "skeptical"
                )
                l_gest = beat.listener_gesture if beat.listener_gesture in ANIMATION_IDS else "nod"
                listener_reactions.append(
                    ListenerReactionDraft(character=other, expression=l_expr, gesture=l_gest, intensity=0.85)
                )

            events.append(
                TimelineEventDraft(
                    time=round(t_cursor, 2),
                    character=actor,
                    animation=anim,
                    expression=expr,
                    emotion=beat.emotion if beat.emotion in EXPRESSION_IDS else expr,
                    dialogue=beat.dialogue.strip(),
                    camera=cam,
                    camera_target=cam_target,
                    target_character=other,
                    sound=snd,
                    vfx=vfx,
                    lighting=light,
                    transition=trans,
                    intensity=beat.intensity,
                    camera_fov=sb_shot.fov_deg if sb_shot else None,
                    dutch_deg=sb_shot.dutch_deg if sb_shot else 0.0,
                    pause_after_sec=beat.pause_after_sec,
                    listener_reactions=listener_reactions,
                )
            )
            word_est = max(2.0, len(beat.dialogue.split()) * 0.36 + beat.pause_after_sec)
            t_cursor += word_est

        # Continuity check: filter blocked terms if any slipped through
        full_dialogue = " ".join(ev.dialogue or "" for ev in events)
        if contains_blocked_terms(full_dialogue, self.cfg.safety.blocked_terms):
            raise ValueError("ContinuitySupervisor detected blocked terms in directed script")

        draft = EpisodeDraftTimeline(
            episode_id=episode_id,
            title=script.title,
            category=script.category if script.category in STORY_CATEGORIES else "school_comedy",
            environment=env_id,
            duration_preset=script.duration_preset,
            style_preset=style_preset,
            intended_duration_sec=max(15.0, min(125.0, round(t_cursor + 1.2, 1))),
            random_seed=seed,
            characters=cast,
            events=events,
            metadata={
                "hook": script.hook,
                "running_gag": script.running_gag,
                "writers_room": True,
            },
        )
        self.repo.log_agent_execution(
            agent_name="ContinuitySupervisor",
            stage="storyboard_continuity",
            duration_ms=int((time.monotonic() - t0) * 1000),
            success=True,
            episode_id=episode_id,
            summary=f"validated {len(events)} shots ({style_preset}) in {env_id}",
        )
        return draft
