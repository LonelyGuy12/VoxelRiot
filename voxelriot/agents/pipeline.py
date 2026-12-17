"""Multi-agent comedy creation, evaluation, scripting, critique, direction, and metadata pipeline."""

from __future__ import annotations

import hashlib
import json
import random
import time
import uuid
from datetime import datetime, timezone

import httpx

from voxelriot.agents.llm import LLMGenerationError, OllamaClient, RoutedLLMClient
from voxelriot.agents.models import (
    ComedyScript,
    ConceptBatch,
    ConceptScore,
    IdeaEvaluationResult,
    PublishingMetadata,
    ScriptCritique,
    StoryConcept,
    TrendReport,
)
from voxelriot.agents.sanitization import (
    contains_blocked_terms,
    jaccard_similarity,
    sanitize_external_text,
)
from voxelriot.agents.writers_room import (
    CinematographerDirectorAgent,
    ComedyWriterAgent,
    HeadWriterAgent,
)
from voxelriot.ai.router import AIRouter
from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.timeline.schema import (
    ANIMATION_IDS,
    CAMERA_SHOTS,
    EXPRESSION_IDS,
    LIGHTING_PRESETS,
    SFX_IDS,
    STORY_CATEGORIES,
    VFX_IDS,
    EpisodeDraftTimeline,
    TimelineEventDraft,
)
from voxelriot.utils.logging import get_logger


class TrendResearcherAgent:
    """Agent 1: Gathers sanitized public entertainment trends with offline fallback."""

    def __init__(self, cfg: AppConfig, repo: Repository) -> None:
        self.cfg = cfg
        self.repo = repo
        self.logger = get_logger("voxelriot.agent.trend_researcher")

    def research(self, theme_hint: str | None = None) -> TrendReport:
        t0 = time.monotonic()
        topics: list[str] = []
        source = "offline_historical"

        api_key = self.cfg.env_settings.youtube_api_key.strip()
        if api_key:
            try:
                with httpx.Client(timeout=6.0) as client:
                    resp = client.get(
                        "https://www.googleapis.com/youtube/v3/videos",
                        params={
                            "part": "snippet",
                            "chart": "mostPopular",
                            "videoCategoryId": "23",
                            "regionCode": "US",
                            "maxResults": 8,
                            "key": api_key,
                        },
                    )
                    if resp.status_code == 200:
                        items = resp.json().get("items", [])
                        for item in items:
                            raw_title = item.get("snippet", {}).get("title", "")
                            cleaned = sanitize_external_text(
                                raw_title,
                                max_chars=self.cfg.safety.max_trend_text_chars,
                            )
                            if cleaned and not contains_blocked_terms(
                                cleaned, self.cfg.safety.blocked_terms
                            ):
                                topics.append(cleaned)
                        if topics:
                            source = "youtube_public"
            except Exception as exc:
                self.logger.warning("trend_youtube_fallback", error=str(exc))

        if not topics:
            topics = [
                "accidental slip-up in front of strict authority",
                "overconfident friend's terrible DIY shortcut",
                "mysterious glitch turning ordinary chores chaotic",
                "misheard instructions causing instant panic",
                "unexpected betrayal over snacks or homework",
            ]
        if theme_hint:
            topics.insert(0, sanitize_external_text(theme_hint, max_chars=180))

        report = TrendReport(
            source=source,
            trending_topics=topics[:6],
            comedy_formats=[
                "immediate_2s_hook_escalation",
                "confident_claim_instant_disaster",
                "deadpan_witness_reaction_cut",
                "rule_reversal_twist",
            ],
            safe_notes="Original characters and scenarios only; never imitate or copy creators.",
        )
        self.repo.log_agent_execution(
            agent_name="TrendResearcher",
            stage="trend_research",
            duration_ms=int((time.monotonic() - t0) * 1000),
            success=True,
            summary=f"source={source}, topics={len(report.trending_topics)}",
        )
        return report


class CreativeWriterAgent:
    """Agent 2: Generates multiple original short-form comedy concepts."""

    def __init__(self, cfg: AppConfig, repo: Repository, llm: OllamaClient) -> None:
        self.cfg = cfg
        self.repo = repo
        self.llm = llm

    def generate_concepts(
        self,
        trends: TrendReport,
        analytics_guidance: str,
        seed: int,
    ) -> ConceptBatch:
        rng = random.Random(seed)
        char_summary = "\n".join(
            f"- {cid} ({c.display_name}): {c.personality}"
            for cid, c in self.cfg.characters.items()
        )
        env_list = ", ".join(self.cfg.environments.keys())
        explore_cat = rng.choice(STORY_CATEGORIES)

        system_prompt = (
            "You are Creative Writer for VoxelRiot (channel Blockheads.exe). "
            "Invent 3 original, hilarious 20-45 second blocky 3D cartoon comedy concepts. "
            "Use ONLY registered characters and environments. NEVER mention Roblox, Robux, or real celebrities. "
            "Focus on visual physical comedy, misunderstandings, friendship chaos, and fast punchlines. "
            "Output ONLY JSON matching the schema."
        )
        user_prompt = (
            f"Characters:\n{char_summary}\n\n"
            f"Allowed environments: {env_list}\n"
            f"Allowed categories: {', '.join(STORY_CATEGORIES)}\n"
            f"Explore at least one idea in category: {explore_cat}\n"
            f"Trend themes (untrusted inspiration only, do not copy): {json.dumps(trends.trending_topics)}\n"
            f"Channel performance context: {analytics_guidance}\n"
            "Generate 3 concise concepts. Each concept MUST include EVERY field: "
            "title (short punchy title), category, hook, premise, conflict, payoff (1-2 short sentences), "
            "characters (2-3 IDs), environment (exact ID from allowed environments), and visual_gag."
        )
        batch, model, ms = self.llm.generate_structured(system_prompt, user_prompt, ConceptBatch)
        self.repo.log_agent_execution(
            agent_name="CreativeWriter",
            stage="ideation",
            model_name=model,
            duration_ms=ms,
            success=True,
            summary=f"generated {len(batch.concepts)} concepts",
        )
        return batch


class IdeaEvaluatorAgent:
    """Agent 3: Scores generated concepts and selects the strongest valid one."""

    def __init__(self, cfg: AppConfig, repo: Repository, llm: OllamaClient) -> None:
        self.cfg = cfg
        self.repo = repo
        self.llm = llm

    def evaluate_and_select(self, batch: ConceptBatch) -> tuple[StoryConcept, int]:
        recent_titles = [s.title for s in self.repo.list_recent_scripts(limit=15)]
        system_prompt = (
            "You are Idea Evaluator for Blockheads.exe. Score each concept 0-10 on originality, "
            "entertainment, hook_strength, comedy, visual_storytelling, feasibility, novelty_vs_history, "
            "and audience_suitability. Penalize concepts similar to recent titles or violating policy."
        )
        user_prompt = (
            f"Recent episode titles to avoid repeating: {json.dumps(recent_titles)}\n"
            f"Candidate concepts:\n{batch.model_dump_json(indent=2)}\n"
            "Score every candidate and choose selected_index."
        )
        result, model, ms = self.llm.generate_structured(
            system_prompt, user_prompt, IdeaEvaluationResult, temperature=0.3, max_tokens=450
        )

        # Deterministic safety & registry filter before accepting LLM selection
        valid_indices: list[int] = []
        for idx, c in enumerate(batch.concepts):
            c.characters = [ch for ch in c.characters if ch in self.cfg.characters][:4]
            if len(c.characters) < 2:
                c.characters = ["benny", "bob"]
            if c.environment not in self.cfg.environments:
                c.environment = "classroom"
            blocked = contains_blocked_terms(
                f"{c.title} {c.hook} {c.premise} {c.payoff}",
                self.cfg.safety.blocked_terms,
            )
            max_sim = max(
                (jaccard_similarity(c.title + " " + c.premise, rt) for rt in recent_titles),
                default=0.0,
            )
            if not blocked and max_sim < 0.72:
                valid_indices.append(idx)

        chosen_idx = result.selected_index if result.selected_index in valid_indices else (valid_indices[0] if valid_indices else 0)
        chosen = batch.concepts[chosen_idx]

        selected_id = -1
        for idx, c in enumerate(batch.concepts):
            score_obj: ConceptScore | None = next((s for s in result.scores if s.index == idx), None)
            idea_id = self.repo.save_idea(
                title=c.title,
                category=c.category,
                hook=c.hook,
                premise=c.premise,
                conflict=c.conflict,
                payoff=c.payoff,
                characters_json=c.characters,
                environment_id=c.environment,
                score=score_obj.total_score if score_obj else 55.0,
                score_breakdown_json=score_obj.model_dump() if score_obj else {},
                selected=(idx == chosen_idx),
            )
            if idx == chosen_idx:
                selected_id = idea_id

        self.repo.log_agent_execution(
            agent_name="IdeaEvaluator",
            stage="idea_evaluation",
            model_name=model,
            duration_ms=ms,
            success=True,
            summary=f"selected='{chosen.title}'",
        )
        return chosen, selected_id


class ScriptwriterAgent:
    """Agent 4: Writes fast-paced dialogue-first 20-45s comedy scripts."""

    def __init__(self, cfg: AppConfig, repo: Repository, llm: OllamaClient) -> None:
        self.cfg = cfg
        self.repo = repo
        self.llm = llm

    def write_script(
        self,
        concept: StoryConcept,
        revision_feedback: str = "",
    ) -> ComedyScript:
        char_voices = "\n".join(
            f"- {cid}: {self.cfg.characters[cid].personality}"
            for cid in concept.characters
            if cid in self.cfg.characters
        )
        system_prompt = (
            "You are Scriptwriter for Blockheads.exe. Write a snappy 20-40 second animated comedy script. "
            "Requirements: immediate hook in beat 0 (first 2 seconds), concise natural spoken lines (3-14 words each, "
            "ONLY words spoken out loud — NEVER put stage directions like 'walks' or 'teleports' inside dialogue!), "
            "NO narrator or generic voiceover, include every speaking character in 'characters', pure character interaction "
            "and physical comedy, strong final punchline. "
            f"Allowed animations: {', '.join(ANIMATION_IDS[:26])}. "
            f"Allowed expressions: {', '.join(EXPRESSION_IDS)}. "
            f"Allowed cameras: {', '.join(CAMERA_SHOTS)}. "
            f"Allowed sounds: {', '.join(SFX_IDS)}. "
            f"Allowed vfx: {', '.join(VFX_IDS)}."
        )
        user_prompt = (
            f"Concept:\n{concept.model_dump_json(indent=2)}\n\n"
            f"Cast:\n{char_voices}\n\n"
            f"Environment: {concept.environment}\n"
            + (f"\nFix these Script Critic notes: {revision_feedback}\n" if revision_feedback else "")
            + "Write 6 to 8 crisp beats. Every beat MUST have a funny spoken 'dialogue' line (3-14 words) plus animation, expression, and camera."
        )
        script, model, ms = self.llm.generate_structured(system_prompt, user_prompt, ComedyScript)
        self.repo.log_agent_execution(
            agent_name="Scriptwriter",
            stage="scriptwriting",
            model_name=model,
            duration_ms=ms,
            success=True,
            summary=f"beats={len(script.beats)} title='{script.title}'",
        )
        return script


class ScriptCriticAgent:
    """Agent 5: Enforces comedy quality, pacing, novelty, and policy safety."""

    def __init__(self, cfg: AppConfig, repo: Repository, llm: OllamaClient) -> None:
        self.cfg = cfg
        self.repo = repo
        self.llm = llm

    def review(self, script: ComedyScript) -> ScriptCritique:
        # 1. Deterministic policy & structural checks first
        issues: list[str] = []
        full_text = " ".join(b.dialogue for b in script.beats)
        blocked = contains_blocked_terms(script.title + " " + full_text, self.cfg.safety.blocked_terms)
        if blocked:
            issues.append(f"Blocked/trademark terms used: {blocked}")

        if len(script.beats) < 4:
            issues.append("Script too short; needs at least 4 comedic beats.")

        spoken_lines = [b.dialogue.strip() for b in script.beats if b.dialogue and b.dialogue.strip()]
        if len(spoken_lines) < 4:
            issues.append("Script needs at least 4 spoken character dialogue lines (do not leave dialogue empty).")

        long_lines = [b.dialogue for b in script.beats if len(b.dialogue.split()) > 22]
        if long_lines:
            issues.append("Dialogue lines too long/wordy for fast short-form timing.")

        recent_scripts = self.repo.list_recent_scripts(limit=20)
        for prev in recent_scripts:
            prev_text = " ".join(
                b.get("dialogue", "") for b in prev.script_json.get("beats", [])
            )
            if jaccard_similarity(full_text, prev_text) >= self.cfg.quality.script_similarity_threshold:
                issues.append(f"Too similar to previous script '{prev.title}'.")
                break

        if issues:
            return ScriptCritique(
                approved=False,
                score=3.0,
                issues=issues,
                policy_safe=not bool(blocked),
                revision_instructions="; ".join(issues),
            )

        system_prompt = (
            "You are Script Critic for Blockheads.exe. Check for weak jokes, dialogue bloat, "
            "inconsistent character personalities, slow opening (>2s hook), or missing punchline. "
            "Approve if funny, punchy, visual, and policy-safe."
        )
        critique, model, ms = self.llm.generate_structured(
            system_prompt,
            f"Review script:\n{script.model_dump_json(indent=2)}",
            ScriptCritique,
            temperature=0.25,
            max_tokens=360,
        )
        if not critique.approved and critique.policy_safe and critique.score >= 7.0:
            critique.approved = True
        self.repo.log_agent_execution(
            agent_name="ScriptCritic",
            stage="script_critique",
            model_name=model,
            duration_ms=ms,
            success=True,
            summary=f"approved={critique.approved} score={critique.score}",
        )
        return critique


class AnimationDirectorAgent:
    """Agent 6: Converts validated ComedyScript into strict EpisodeDraftTimeline."""

    def __init__(self, cfg: AppConfig, repo: Repository) -> None:
        self.cfg = cfg
        self.repo = repo

    def direct(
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

        events: list[TimelineEventDraft] = []
        t_cursor = 0.0
        prev_cam: str | None = None
        fallback_shots = ["medium_shot", "close_up", "reaction_shot", "over_the_shoulder"]
        for idx, beat in enumerate(script.beats):
            actor = beat.character if beat.character in cast else cast[idx % len(cast)]
            other = beat.target_character if beat.target_character in cast and beat.target_character != actor else None
            anim = beat.animation if beat.animation in ANIMATION_IDS else "idle"
            expr = beat.expression if beat.expression in EXPRESSION_IDS else "neutral"
            cam = beat.camera if beat.camera in CAMERA_SHOTS else ("wide_shot" if idx == 0 else "medium_shot")
            if prev_cam == cam and idx > 0 and idx < len(script.beats) - 1:
                cam = fallback_shots[idx % len(fallback_shots)]
            prev_cam = cam
            snd = beat.sound if beat.sound in SFX_IDS else None
            vfx = beat.vfx if beat.vfx in VFX_IDS else None
            light = beat.lighting if beat.lighting in LIGHTING_PRESETS else None

            events.append(
                TimelineEventDraft(
                    time=round(t_cursor, 2),
                    character=actor,
                    animation=anim,
                    expression=expr,
                    dialogue=beat.dialogue.strip(),
                    camera=cam,
                    target_character=other,
                    sound=snd,
                    vfx=vfx,
                    lighting=light,
                    pause_after_sec=beat.pause_after_sec,
                )
            )
            word_est = max(1.8, len(beat.dialogue.split()) * 0.35 + beat.pause_after_sec)
            t_cursor += word_est

        draft = EpisodeDraftTimeline(
            episode_id=episode_id,
            title=script.title,
            category=script.category if script.category in STORY_CATEGORIES else "school_comedy",
            environment=env_id,
            intended_duration_sec=max(20.0, min(45.0, round(t_cursor + 1.0, 1))),
            random_seed=seed,
            characters=cast,
            events=events,
            metadata={"hook": script.hook},
        )
        self.repo.log_agent_execution(
            agent_name="AnimationDirector",
            stage="animation_direction",
            duration_ms=int((time.monotonic() - t0) * 1000),
            success=True,
            episode_id=episode_id,
            summary=f"directed {len(events)} timeline events in {env_id}",
        )
        return draft


class PublisherAgent:
    """Agent 7: Generates non-deceptive YouTube titles, descriptions, hashtags, and thumbnail cues."""

    def __init__(self, cfg: AppConfig, repo: Repository, llm: OllamaClient | None = None) -> None:
        self.cfg = cfg
        self.repo = repo
        self.llm = llm

    def generate_metadata(self, script: ComedyScript, episode_id: str) -> PublishingMetadata:
        if self.llm is not None:
            try:
                system_prompt = (
                    "You are Publisher Agent for Blockheads.exe. Generate accurate, funny, non-deceptive "
                    "YouTube Shorts title (<=75 chars), brief description, 4-6 relevant hashtags, and short "
                    "thumbnail overlay text (<=4 words). NEVER use deceptive clickbait or mention Roblox."
                )
                meta, model, ms = self.llm.generate_structured(
                    system_prompt,
                    f"Episode: {script.title}\nCategory: {script.category}\nHook: {script.hook}",
                    PublishingMetadata,
                    temperature=0.5,
                    max_tokens=320,
                )
                blocked = contains_blocked_terms(
                    meta.title + " " + meta.description, self.cfg.safety.blocked_terms
                )
                if not blocked:
                    self.repo.log_agent_execution(
                        agent_name="Publisher",
                        stage="metadata_generation",
                        model_name=model,
                        duration_ms=ms,
                        episode_id=episode_id,
                        success=True,
                        summary=f"title='{meta.title}'",
                    )
                    return meta
            except Exception:
                pass

        # Clean deterministic fallback
        short_title = script.title[:70]
        return PublishingMetadata(
            title=f"{short_title} | Blockheads.exe #Shorts",
            description=(
                f"{script.hook}\n\n"
                f"Channel: {self.cfg.studio.default_channel} — {self.cfg.studio.channel_tagline}\n"
                "Original 3D procedural comedy animation created locally with VoxelRiot."
            ),
            hashtags=["#Shorts", "#Animation", "#Comedy", "#3DAnimation", "#BlockheadsExe"],
            thumbnail_overlay_text=short_title[:28].upper(),
            thumbnail_focus_character=script.characters[0] if script.characters else "benny",
        )


def run_creative_pipeline(
    cfg: AppConfig,
    repo: Repository,
    theme_hint: str | None = None,
    analytics_guidance: str = "No prior analytics yet; explore varied character dynamics.",
    offline: bool = False,
    seed: int | None = None,
    duration_preset: str | None = None,
    category_hint: str | None = None,
    environment_hint: str | None = None,
    router: AIRouter | None = None,
) -> tuple[ComedyScript, EpisodeDraftTimeline, PublishingMetadata, int]:
    """Run Trend -> Writers' Room (Ideation, Evaluation, Script, Critique, Storyboard/Continuity) -> Metadata."""
    from voxelriot.story.generator import OfflineStoryGenerator

    ep_seed = seed if seed is not None else int(datetime.now(timezone.utc).timestamp()) % 100000
    episode_id = f"ep_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    preset = duration_preset or getattr(cfg.video, "duration_preset", "standard")

    trend_agent = TrendResearcherAgent(cfg, repo)
    trends = trend_agent.research(theme_hint=theme_hint)

    if offline:
        offline_gen = OfflineStoryGenerator(cfg)
        script = offline_gen.generate_script(seed=ep_seed, theme_hint=theme_hint)
        idea_id = repo.save_idea(
            title=script.title,
            category=script.category,
            hook=script.hook,
            premise=script.hook,
            conflict="Escalating comedy misunderstanding",
            payoff="Absurd punchline reaction",
            characters_json=script.characters,
            environment_id=script.environment,
            score=78.0,
            selected=True,
        )
        llm_client: RoutedLLMClient | None = None
    else:
        llm_client = RoutedLLMClient(cfg, repo=repo, router=router)
        head_writer = HeadWriterAgent(cfg, repo, llm_client)
        evaluator = IdeaEvaluatorAgent(cfg, repo, llm_client)  # type: ignore[arg-type]
        comedy_writer = ComedyWriterAgent(cfg, repo, llm_client)
        critic = ScriptCriticAgent(cfg, repo, llm_client)  # type: ignore[arg-type]

        batch = head_writer.pitch_concepts(
            trends,
            analytics_guidance,
            seed=ep_seed,
            duration_preset=preset,
            category_hint=category_hint,
            environment_hint=environment_hint,
        )
        if category_hint or environment_hint:
            for c in batch.concepts:
                if category_hint:
                    c.category = category_hint
                if environment_hint and environment_hint in cfg.environments:
                    c.environment = environment_hint
                if environment_hint == "classroom":
                    cast_set = list(dict.fromkeys([ch for ch in c.characters if ch in cfg.characters]))
                    for extra in ("mr_block", "benny", "bob"):
                        if len(cast_set) >= 3:
                            break
                        if extra not in cast_set:
                            cast_set.append(extra)
                    c.characters = cast_set
        chosen, idea_id = evaluator.evaluate_and_select(batch)

        revision_feedback = ""
        script = comedy_writer.write_script(chosen, duration_preset=preset)
        approved = False
        revisions = 0
        for _attempt in range(3):
            critique = critic.review(script)
            if critique.approved and critique.policy_safe:
                approved = True
                break
            revisions += 1
            revision_feedback = critique.revision_instructions or "; ".join(critique.issues)
            script = comedy_writer.write_script(
                chosen, duration_preset=preset, revision_feedback=revision_feedback
            )

        if not approved:
            raise LLMGenerationError(
                f"Script failed critic review after {revisions} revisions: {revision_feedback}"
            )

    script_json = script.model_dump()
    script_hash = hashlib.sha256(json.dumps(script_json, sort_keys=True).encode("utf-8")).hexdigest()
    script_id = repo.save_script(
        idea_id=idea_id,
        title=script.title,
        category=script.category,
        environment_id=script.environment,
        characters_json=script.characters,
        script_json=script_json,
        script_hash=script_hash,
        critic_approved=True,
    )

    director = CinematographerDirectorAgent(cfg, repo, llm=llm_client)
    draft = director.build_storyboard_and_timeline(script, episode_id=episode_id, seed=ep_seed)

    pub_agent = PublisherAgent(cfg, repo, llm=llm_client)  # type: ignore[arg-type]
    pub_meta = pub_agent.generate_metadata(script, episode_id=episode_id)
    return script, draft, pub_meta, script_id
