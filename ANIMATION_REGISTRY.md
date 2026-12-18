# VoxelRiot 3.0 Animation & Behavior Registry

All animations execute procedurally inside `godot/scripts/character_rig.gd` on the 11-bone articulated skeleton (`hips`, `torso`, `head`, `arm_l`, `forearm_l`, `arm_r`, `forearm_r`, `leg_l`, `calf_l`, `leg_r`, `calf_r`) with squash-and-stretch, foot-grounded leg compensation, layered speaking gestures, listener reactions, and strict external-narration mouth discipline.

## 1. Body Animation Catalog (`ANIMATION_LIBRARY`, 66 Actions)

| Category | Supported Animation IDs |
|---|---|
| **Locomotion (15)** | `idle`, `walk`, `run`, `sprint`, `sneak`, `jump`, `land`, `turn`, `stumble`, `crawl`, `climb`, `fall`, `trip`, `teleport`, `ragdoll` |
| **Storytelling & Prop Interactions (30)** | `point`, `wave`, `explain`, `shrug`, `nod`, `shake_head`, `look_around`, `look_behind`, `hold_object`, `pick_up_object`, `put_down_object`, `drop_object`, `throw_object`, `open_door`, `close_door`, `sit`, `stand`, `lie_down`, `wake_up`, `use_phone`, `read_book`, `eat_food`, `write`, `carry_box`, `push_object`, `press_button`, `drive_vehicle`, `hold_microphone`, `give_object`, `shake_hands`, `hug`, `interact_furniture`, `conversation_gesture` |
| **Comedy & Reactions (16)** | `double_take`, `dramatic_recoil`, `facepalm`, `laugh`, `awkward_stare`, `panic`, `embarrassment`, `anger`, `tantrum`, `cry`, `shock`, `confusion`, `frustration`, `fear`, `sarcastic_reaction`, `celebration`, `victory_pose`, `dance`, `dramatic_collapse`, `slow_turn`, `stare_disbelief` |
| **Special & Transformation Actions (7)** | `levitation`, `transformation`, `energy_charging`, `superpower_activation`, `dramatic_entrance`, `knockback`, `stage_performance` |

## 2. Facial Expression Layers (`godot/scripts/character_rig.gd` + `textures.py`)

Uses layered `512x256` & `512x512` transparent 2D cartoon decal planes (`eyes_quad`, `brows_quad`, `mouth_quad`, `fx_quad`):
- **Expressions (24 tokens):** `neutral`, `happy`, `smile`, `angry`, `shocked`, `shock`, `scared`, `confused`, `embarrassed`, `sad`, `frown`, `crying`, `suspicious`, `smug`, `laughing`, `exhausted`, `blank`, `exaggerated_comedy`, `panic`, `sarcastic`, `wide_eyed`, `determined`, `skeptical`, `shadow_grin`.
- **Lip-Sync Visemes (7):** `AA`, `EE`, `OO`, `FV`, `L`, `M`, `rest` — activated **strictly when `is_speaking == true && not is_external_narration`**.

## 3. Character Transformations (`godot/scripts/transformation_controller.gd`, 14 States)

`shadow_silhouette`, `glowing_body`, `electrified`, `giant`, `miniature`, `ghost`, `robot`, `fire_powered`, `ice_powered`, `energy_powered`, `costume_swap`, `dirt_damage`, `invisible`, `magic_sparkle`.

## 4. Background Crowd Behaviors (`godot/scripts/crowd_manager.gd`, 12 Modes)

`idle`, `sitting`, `standing`, `talking`, `walking`, `watching`, `clapping`, `cheering`, `laughing`, `looking`, `surprised`, `fleeing`. Supports up to `320` GPU `MultiMeshInstance3D` spectators + `12` featured close-range textured NPCs.

## 5. Cinematic Camera & VFX Registries

- **Camera Shots (22):** `establishing_shot`, `wide_shot`, `medium_wide`, `medium_shot`, `two_shot`, `close_up`, `extreme_close_up`, `over_the_shoulder`, `overhead_shot`, `high_angle`, `low_angle`, `character_tracking`, `dolly`, `push_in`, `pull_out`, `orbit_shot`, `pan`, `whip_pan`, `tilt`, `dramatic_zoom`, `snap_zoom`, `crash_zoom`, `dutch_angle`, `reaction_shot`. Adapts seamlessly to `3:4` (`720x960`) and `9:16` (`1080x1920`).
- **VFX Registry (28):** `lightning`, `electricity_arcs`, `energy_beam`, `ground_impact`, `energy_shockwave`, `aura`, `wifi_waves`, `wifi_bars`, `radial_spikes`, `transformation_flash`, `smoke`, `dust`, `sparks`, `floating_debris`, `cartoon_explosion`, `ground_cracks`, `magical_particles`, `speed_lines`, `glowing_eyes`, `blackout`, `lighting_shift`, `screen_flash`, `camera_shake`, `sparkle_pop`, `confetti_burst`, `question_mark_pop`, `exclamation_pop`, `sweat_drop`.
