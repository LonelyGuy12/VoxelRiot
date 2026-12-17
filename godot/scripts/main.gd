extends Node3D

## Main deterministic timeline playback controller for VoxelRiot Godot 4 rendering.

const BlockCharacterScript = preload("res://scripts/character_rig.gd")
const EnvironmentBuilderScript = preload("res://scripts/environment_builder.gd")
const CameraDirectorScript = preload("res://scripts/camera_director.gd")
const VfxManagerScript = preload("res://scripts/vfx_manager.gd")

var manifest: Dictionary = {}
var characters: Dictionary = {}
var env_builder: Node3D
var cam_director: Node3D
var vfx_manager: Node3D

var fps: int = 30
var total_frames: int = 600
var total_duration_sec: float = 20.0
var frame_index: int = 0
var base_ambient_color: Color = Color.html("#FFFBEB")
var base_ambient_energy: float = 0.9
var base_key_energy: float = 1.3


func _ready() -> void:
	var timeline_path := _resolve_timeline_arg()
	if timeline_path.is_empty() or not FileAccess.file_exists(timeline_path):
		push_error("VoxelRiot timeline file not found: " + timeline_path)
		get_tree().quit(2)
		return

	var json_text := FileAccess.get_file_as_string(timeline_path)
	var parsed: Variant = JSON.parse_string(json_text)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("Invalid JSON manifest in: " + timeline_path)
		get_tree().quit(3)
		return
	manifest = parsed

	# Support either compiled manifests or direct draft timelines
	if not manifest.has("animation_tracks") and (manifest.has("events") or manifest.has("timeline")):
		manifest = _compile_minimal_draft(manifest)

	fps = int(manifest.get("fps", 30))
	total_duration_sec = maxf(1.0, float(manifest.get("total_duration_sec", 20.0)))
	total_frames = int(manifest.get("total_frames", int(ceil(total_duration_sec * float(fps)))))

	if not OS.get_cmdline_args().has("--resolution"):
		var target_w := int(manifest.get("width", 1080))
		var target_h := int(manifest.get("height", 1920))
		get_window().size = Vector2i(target_w, target_h)

	_setup_lighting_and_world()
	_setup_environment()
	_setup_characters()
	_setup_camera_and_overlay()

	# Render initial frame t=0 cleanly before frame 0 is captured
	_apply_frame(0.0)


func _process(_delta: float) -> void:
	frame_index += 1
	if frame_index >= total_frames:
		get_tree().quit(0)
		return
	var t := float(frame_index) / float(fps)
	_apply_frame(t)


func _resolve_timeline_arg() -> String:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--timeline="):
			return arg.substr("--timeline=".length())
	return ProjectSettings.globalize_path("res://../examples/classroom_chaos.json")


func _setup_lighting_and_world() -> void:
	var env_cfg: Dictionary = manifest.get("environment_config", {})
	base_ambient_color = Color.html(str(env_cfg.get("ambient_light_color", "#FFFBEB")))
	base_ambient_energy = float(env_cfg.get("ambient_energy", 0.52))
	base_key_energy = float(env_cfg.get("key_light_energy", 0.92))

	var world_env := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color.html("#0F172A")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = base_ambient_color
	env.ambient_light_energy = base_ambient_energy
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	world_env.environment = env
	add_child(world_env)

	var key_light := DirectionalLight3D.new()
	key_light.rotation_degrees = Vector3(-52.0, 28.0, 0.0)
	key_light.light_energy = base_key_energy
	key_light.shadow_enabled = true
	add_child(key_light)

	var fill_light := DirectionalLight3D.new()
	fill_light.rotation_degrees = Vector3(-35.0, -140.0, 0.0)
	fill_light.light_energy = 0.45
	fill_light.light_color = Color.html("#DBEAFE")
	add_child(fill_light)

	var canvas := CanvasLayer.new()
	add_child(canvas)
	var fade_rect := ColorRect.new()
	fade_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	fade_rect.color = Color(0, 0, 0, 0)
	canvas.add_child(fade_rect)

	vfx_manager = VfxManagerScript.new()
	add_child(vfx_manager)
	vfx_manager.setup(world_env, key_light, fill_light, fade_rect)


func _setup_environment() -> void:
	env_builder = EnvironmentBuilderScript.new()
	add_child(env_builder)
	var env_id := str(manifest.get("environment", "classroom"))
	var env_cfg: Dictionary = manifest.get("environment_config", {})
	var seed_val := int(manifest.get("random_seed", 42))
	env_builder.build(env_id, env_cfg, seed_val)


func _setup_characters() -> void:
	var char_list: Array = manifest.get("characters", [])
	var seed_base := int(manifest.get("random_seed", 42))
	for i in range(char_list.size()):
		var cdef: Dictionary = char_list[i]
		var cid := str(cdef.get("id", "benny"))
		var pos_arr: Array = cdef.get("position", [float(i - 1) * 1.4, 0.0, 0.0])
		var pos := Vector3(float(pos_arr[0]), float(pos_arr[1]), float(pos_arr[2]))
		var yaw := float(cdef.get("yaw_deg", 0.0))
		var ch: Node3D = BlockCharacterScript.new()
		add_child(ch)
		ch.setup(cdef, pos, yaw, seed_base + i * 17)
		characters[cid] = ch


func _setup_camera_and_overlay() -> void:
	var cam := Camera3D.new()
	add_child(cam)
	cam_director = CameraDirectorScript.new()
	add_child(cam_director)
	cam_director.setup(cam, env_builder)


func _apply_frame(t: float) -> void:
	var anim_tracks: Array = manifest.get("animation_tracks", [])
	var expr_tracks: Array = manifest.get("expression_tracks", [])
	var dialogue_tracks: Array = manifest.get("dialogue_tracks", [])
	var camera_tracks: Array = manifest.get("camera_tracks", [])
	var lighting_tracks: Array = manifest.get("lighting_tracks", [])
	var vfx_tracks: Array = manifest.get("vfx_tracks", [])
	var transitions: Array = manifest.get("transitions", [])

	var speaker_id := ""
	var lip_amp := 0.0
	for d in dialogue_tracks:
		var ds := float(d.get("start_sec", 0.0))
		var de := float(d.get("end_sec", 0.0))
		if t >= ds and t <= de:
			speaker_id = str(d.get("character", ""))
			var frames: Array = d.get("lip_sync_frames", [])
			if not frames.is_empty():
				var idx := clampi(int(round((t - ds) * float(fps))), 0, frames.size() - 1)
				lip_amp = float(frames[idx])
			else:
				lip_amp = 0.25 + 0.65 * absf(sin((t - ds) * 14.0))
			break

	for cid in characters.keys():
		var ch: Node3D = characters[cid]
		var anim := "idle"
		var target_pos: Vector3 = ch.current_pos
		var target_char_id := ""
		var has_target_pos := false

		for a in anim_tracks:
			if str(a.get("character", "")) == cid and t >= float(a.get("start_sec", 0.0)) and t <= float(a.get("end_sec", 0.0)):
				anim = str(a.get("animation", "idle"))
				target_char_id = str(a.get("target_character", ""))
				if a.get("target_position") != null:
					var tp: Array = a.get("target_position")
					if tp.size() == 3:
						target_pos = Vector3(float(tp[0]), float(tp[1]), float(tp[2]))
						has_target_pos = true
				break

		var expr := "neutral"
		for ex in expr_tracks:
			if str(ex.get("character", "")) == cid and t >= float(ex.get("start_sec", 0.0)) and t <= float(ex.get("end_sec", 0.0)):
				expr = str(ex.get("expression", "neutral"))
				break

		var look_pos := Vector3(0.0, 1.4, 2.0)
		var has_look := false
		if not target_char_id.is_empty() and characters.has(target_char_id):
			look_pos = characters[target_char_id].position
			has_look = true
		elif not speaker_id.is_empty() and speaker_id != cid and characters.has(speaker_id):
			look_pos = characters[speaker_id].position
			has_look = true
		elif has_target_pos:
			look_pos = target_pos
			has_look = true

		ch.update_state(t, anim, expr, lip_amp, speaker_id == cid, target_pos, look_pos, has_look)

	var active_shot: Dictionary = {"shot_type": "wide_shot", "start_sec": 0.0, "end_sec": total_duration_sec}
	for c in camera_tracks:
		if t >= float(c.get("start_sec", 0.0)) and t <= float(c.get("end_sec", 0.0)):
			active_shot = c
			break

	cam_director.update_camera(t, active_shot, characters, env_builder.room_bounds)
	vfx_manager.update_lighting(t, lighting_tracks, base_ambient_color, base_ambient_energy, base_key_energy)
	vfx_manager.update_transitions(t, total_duration_sec, transitions)
	vfx_manager.update_vfx(t, vfx_tracks, characters)


func _compile_minimal_draft(draft: Dictionary) -> Dictionary:
	var raw_events: Array = draft.get("events", draft.get("timeline", []))
	var chars: Array = draft.get("characters", ["benny", "bob"])
	var compiled_chars: Array = []
	var defaults := {
		"benny": {"skin_color": "#F3C69F", "torso_color": "#2563EB", "leg_color": "#1E3A8A", "accent_color": "#60A5FA", "hair_style": "messy_tuft", "hair_color": "#5C3A21", "accessories": ["backpack_strap"]},
		"bob": {"skin_color": "#ECC092", "torso_color": "#16A34A", "leg_color": "#14532D", "accent_color": "#4ADE80", "hair_style": "spiky_crop", "hair_color": "#222222", "accessories": ["backward_cap"]},
		"mia": {"skin_color": "#F5D0B5", "torso_color": "#9333EA", "leg_color": "#4C1D95", "accent_color": "#F472B6", "hair_style": "sleek_bob", "hair_color": "#1E1B4B", "accessories": ["round_glasses"]},
		"mr_block": {"skin_color": "#E6B89C", "torso_color": "#1F2937", "leg_color": "#111827", "accent_color": "#DC2626", "hair_style": "flat_top_gray", "hair_color": "#6B7280", "accessories": ["red_tie", "mustache"]},
		"glitch": {"skin_color": "#1E293B", "torso_color": "#06B6D4", "leg_color": "#0F172A", "accent_color": "#A855F7", "hair_style": "voxel_crown", "hair_color": "#22D3EE", "accessories": ["neon_visor"], "glitch_fx": true},
	}
	var positions := [[-1.05, 0.0, 0.25], [1.05, 0.0, 0.25], [0.0, 0.0, -1.9], [0.0, 0.0, 1.8]]
	for i in range(chars.size()):
		var cid := str(chars[i])
		compiled_chars.append({
			"id": cid,
			"display_name": cid.capitalize(),
			"position": positions[i % positions.size()],
			"yaw_deg": 180.0 if cid == "mr_block" else 0.0,
			"appearance": defaults.get(cid, defaults["benny"]),
		})
	var anims: Array = []
	var exprs: Array = []
	var cams: Array = []
	var dials: Array = []
	var vfx: Array = []
	var lights: Array = []
	var max_t := 20.0
	for i in range(raw_events.size()):
		var ev: Dictionary = raw_events[i]
		var s := float(ev.get("time", 0.0))
		var e := float(raw_events[i + 1].get("time", s + 3.2)) if i + 1 < raw_events.size() else s + 3.2
		max_t = maxf(max_t, e)
		var cid := str(ev.get("character", chars[0]))
		if ev.has("animation"):
			anims.append({"start_sec": s, "end_sec": e, "character": cid, "animation": ev["animation"], "target_character": ev.get("target_character", "")})
		if ev.has("expression"):
			exprs.append({"start_sec": s, "end_sec": e, "character": cid, "expression": ev["expression"]})
		if ev.has("camera"):
			cams.append({"start_sec": s, "end_sec": e, "shot_type": ev["camera"], "target_character": cid, "secondary_character": ev.get("target_character", "")})
		if ev.has("dialogue"):
			dials.append({"start_sec": s, "end_sec": e, "character": cid, "text": ev["dialogue"]})
		if ev.has("vfx"):
			vfx.append({"start_sec": s, "end_sec": e, "vfx_type": ev["vfx"], "target_character": cid})
		if ev.has("lighting"):
			lights.append({"start_sec": s, "end_sec": e, "preset": ev["lighting"]})
	return {
		"environment": draft.get("environment", "classroom"),
		"random_seed": draft.get("random_seed", 42),
		"fps": 30,
		"width": 1080,
		"height": 1920,
		"total_duration_sec": max_t,
		"characters": compiled_chars,
		"animation_tracks": anims,
		"expression_tracks": exprs,
		"dialogue_tracks": dials,
		"camera_tracks": cams,
		"vfx_tracks": vfx,
		"lighting_tracks": lights,
	}
