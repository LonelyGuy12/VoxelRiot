"""Offline deterministic story & comedy script generator for zero-LLM demonstrations and tests."""

from __future__ import annotations

import random

from voxelriot.agents.models import ComedyScript, DialogueLineDraft
from voxelriot.core.config import AppConfig


class OfflineStoryGenerator:
    """Produces varied multi-character short comedy scripts without requiring an active LLM."""

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg

    def generate_script(self, seed: int = 42, theme_hint: str | None = None) -> ComedyScript:
        rng = random.Random(seed)
        templates = [
            ComedyScript(
                title="Never Trust Bob's Math Shortcut",
                category="school_comedy",
                environment="classroom",
                characters=["mr_block", "bob", "benny"],
                hook="Bob promises Benny a genius calculator hack right before the pop quiz.",
                beats=[
                    DialogueLineDraft(
                        character="mr_block",
                        dialogue="Pop quiz! Put everything away except one pencil!",
                        animation="point",
                        expression="angry",
                        camera="medium_shot",
                        target_character="benny",
                        sound="dramatic_sting",
                        vfx="exclamation_pop",
                    ),
                    DialogueLineDraft(
                        character="bob",
                        dialogue="Relax Benny, I replaced your pencil with a TV remote!",
                        animation="laugh",
                        expression="smug",
                        camera="close_up",
                        target_character="benny",
                        sound="chuckle_pop",
                    ),
                    DialogueLineDraft(
                        character="benny",
                        dialogue="Wait why did I just press Mute on Mr. Block?!",
                        animation="panic",
                        expression="wide_eyed",
                        camera="reaction_shot",
                        target_character="mr_block",
                        vfx="sweat_drop",
                        sound="surprise_boing",
                    ),
                    DialogueLineDraft(
                        character="mr_block",
                        dialogue="Did you just try to pause your teacher, Benny?!",
                        animation="anger",
                        expression="angry",
                        camera="dramatic_zoom",
                        target_character="benny",
                        lighting="dramatic_dim",
                        sound="awkward_silence",
                    ),
                    DialogueLineDraft(
                        character="bob",
                        dialogue="In my defense, the volume button was stuck!",
                        animation="sarcastic_reaction",
                        expression="smile",
                        camera="close_up",
                        target_character="mr_block",
                        sound="notification_ding",
                    ),
                    DialogueLineDraft(
                        character="benny",
                        dialogue="Abort! Abort! I'm switching schools!",
                        animation="ragdoll",
                        expression="shock",
                        camera="camera_shake",
                        vfx="impact_stars",
                        sound="cartoon_impact",
                        pause_after_sec=1.0,
                    ),
                ],
            ),
            ComedyScript(
                title="Midnight Fridge Glitch Raid",
                category="horror_comedy",
                environment="bedroom",
                characters=["benny", "mia", "glitch"],
                hook="Benny tries to sneak snacks at 2 AM but Glitch spawns in his bedroom.",
                beats=[
                    DialogueLineDraft(
                        character="benny",
                        dialogue="Mission midnight cookie is officially active!",
                        animation="walk",
                        expression="smug",
                        camera="medium_shot",
                        target_character="mia",
                        sound="footstep",
                    ),
                    DialogueLineDraft(
                        character="mia",
                        dialogue="Benny, it is 2 AM and your glowing monitor is literally haunted.",
                        animation="facepalm",
                        expression="sarcastic",
                        camera="close_up",
                        target_character="benny",
                        sound="awkward_silence",
                    ),
                    DialogueLineDraft(
                        character="glitch",
                        dialogue="System error: someone requested extra spicy chaos.",
                        animation="teleport",
                        expression="wide_eyed",
                        camera="dutch_angle",
                        target_character="benny",
                        lighting="glitch_neon",
                        vfx="glitch_burst",
                        sound="glitch_zap",
                    ),
                    DialogueLineDraft(
                        character="benny",
                        dialogue="Why is the toaster floating in my bedroom?!",
                        animation="panic",
                        expression="panic",
                        camera="snap_zoom",
                        target_character="glitch",
                        vfx="exclamation_pop",
                        sound="surprise_boing",
                    ),
                    DialogueLineDraft(
                        character="mia",
                        dialogue="Honestly, still cleaner than your homework folder.",
                        animation="use_phone",
                        expression="sarcastic",
                        camera="reaction_shot",
                        target_character="benny",
                        sound="notification_ding",
                    ),
                    DialogueLineDraft(
                        character="benny",
                        dialogue="Goodnight! I am sleeping under the bed!",
                        animation="ragdoll",
                        expression="shock",
                        camera="wide_shot",
                        vfx="dust_puff",
                        sound="cartoon_impact",
                        pause_after_sec=1.0,
                    ),
                ],
            ),
            ComedyScript(
                title="Mia vs The Overpriced Supermarket",
                category="everyday_relatable",
                environment="supermarket",
                characters=["mia", "bob", "benny"],
                hook="Bob insists he knows a secret checkout coupon that instantly backfires.",
                beats=[
                    DialogueLineDraft(
                        character="bob",
                        dialogue="Watch and learn! Five-dollar cereal? Not with my VIP coupon!",
                        animation="point",
                        expression="smug",
                        camera="medium_shot",
                        target_character="mia",
                        sound="whoosh",
                    ),
                    DialogueLineDraft(
                        character="mia",
                        dialogue="Bob, that is literally a Monopoly Get Out of Jail card.",
                        animation="sarcastic_reaction",
                        expression="sarcastic",
                        camera="close_up",
                        target_character="bob",
                        sound="awkward_silence",
                    ),
                    DialogueLineDraft(
                        character="benny",
                        dialogue="Wait, does it work on ice cream?! Let me try!",
                        animation="jump",
                        expression="smile",
                        camera="reaction_shot",
                        target_character="bob",
                        sound="surprise_boing",
                    ),
                    DialogueLineDraft(
                        character="bob",
                        dialogue="Security alarm! Why is the cart beeping so loudly?!",
                        animation="panic",
                        expression="panic",
                        camera="camera_shake",
                        lighting="alarm_red",
                        vfx="exclamation_pop",
                        sound="dramatic_sting",
                    ),
                    DialogueLineDraft(
                        character="mia",
                        dialogue="I do not know either of these people.",
                        animation="walk",
                        expression="sarcastic",
                        camera="wide_shot",
                        sound="footstep",
                    ),
                    DialogueLineDraft(
                        character="benny",
                        dialogue="Tell the cereal I loved it!",
                        animation="ragdoll",
                        expression="crying",
                        camera="wide_shot",
                        vfx="impact_stars",
                        sound="cartoon_impact",
                        pause_after_sec=1.0,
                    ),
                ],
            ),
        ]
        chosen = rng.choice(templates)
        if theme_hint:
            chosen = chosen.model_copy(
                update={"hook": f"{theme_hint.strip()[:90]} — {chosen.hook}"}
            )
        return chosen
