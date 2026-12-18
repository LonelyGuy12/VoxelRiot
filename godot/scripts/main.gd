extends Node3D

## VoxelRiot 2.0 Main Deterministic Timeline Playback Controller for Godot 4.

const BlockCharacterScript = preload("res://scripts/character_rig.gd")
const EnvironmentBuilderScript = preload("res://scripts/environment_builder.gd")
const CameraDirectorScript = preload("res://scripts/camera_director.gd")
const VfxManagerScript = preload("res://scripts/vfx_manager.gd")
const CrowdManagerScript = preload("res://scripts/crowd_manager.gd")
const VehicleAnimalScript = preload("res://scripts/vehicle_animal_builder.gd")

var manifest: Dictionary = {}
var characters: Dictionary = {}
var env_builder: Node3D
var cam_director: Node3D
var vfx_manager: Node3D
var crowd_manager: Node3D
var veh_animal_builder: Node3D

var fps: int = 30
var total_frames: int = 600
var total_duration_sec: float = 20.0
var frame_index: int = 0
var base_ambient_color: Color = Color.html("#FFFBEB")
var base_ambient_energy: float = 0.65
var base_key_energy: float = 1.15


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

	if not manifest.has("animation_tracks") and (manifest.has("events") or manifest.has("timeline")):
		manifest = _compile_minimal_draft(manifest)

	fps = int(manifest.get("fps", 30))
	total_duration_sec = maxf(1.0, float(manifest.get("total_duration_sec", 20.0)))
	total_frames = int(manifest.get("total_frames", int(ceil(total_duration_sec * float(fps)))))

	if not OS.get_cmdline_args().has("--resolution"):
		var target_w := int(manifest.get("width", 1080))
		var target_h := int(manifest.get("height", 1920))
		get_window().size = Vector2i(target_w, target_h)

	var render_cfg: Dictionary = manifest.get("render_settings", {})
	var msaa_val := int(render_cfg.get("msaa", 2))
	if msaa_val >= 4:
		get_viewport().msaa_3d = Viewport.MSAA_4X
	elif msaa_val >= 2:
		get_viewport().msaa_3d = Viewport.MSAA_2X

	_setup_lighting_and_world()
	_setup_environment()
	_setup_characters()
	_setup_camera_and_overlay()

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
	var style_cfg: Dictionary = manifest.get("visual_style", {})
	var render_cfg: Dictionary = manifest.get("render_settings", {})
	var env_id := str(manifest.get("environment", "classroom"))
	var theme := str(env_cfg.get("theme", "school"))
	var is_outdoor := theme == "outdoor" or env_id in [
		"suburban_exterior", "neighborhood_street", "city_intersection",
		"park", "forest", "playground", "school_playground",
		"backyard", "parking_lot", "city_street"
	]
	var is_night := str(style_cfg.get("time_of_day", "")) == "nighttime" or str(env_cfg.get("lighting", "")) == "nighttime"

	base_ambient_color = Color.html(str(env_cfg.get("ambient_light_color", "#FFFBEB")))
	base_ambient_energy = float(env_cfg.get("ambient_energy", 0.62))
	base_key_energy = float(env_cfg.get("key_light_energy", 1.05))

	var world_env := WorldEnvironment.new()
	var env := Environment.new()
	if is_outdoor:
		var sky := Sky.new()
		var psky := ProceduralSkyMaterial.new()
		if is_night:
			psky.sky_top_color = Color.html("#06091A")
			psky.sky_horizon_color = Color.html("#131D3B")
			psky.ground_bottom_color = Color.html("#08140E")
			psky.ground_horizon_color = Color.html("#11261B")
		else:
			psky.sky_top_color = Color.html("#2563EB")
			psky.sky_horizon_color = Color.html("#93C5FD")
			psky.ground_bottom_color = Color.html("#15803D")
			psky.ground_horizon_color = Color.html("#4ADE80")
		sky.sky_material = psky
		env.background_mode = Environment.BG_SKY
		env.sky = sky
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		env.ambient_light_color = Color.html("#93C5FD") if is_night else base_ambient_color
	else:
		env.background_mode = Environment.BG_COLOR
		env.background_color = Color.html("#0F172A")
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		env.ambient_light_color = base_ambient_color

	env.ambient_light_energy = base_ambient_energy * (0.64 if is_night else (0.58 if is_outdoor else 0.60))
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 0.90 if is_outdoor else 0.88

	# Subtle SSAO grounding shadows & selective bloom on Forward+
	if bool(render_cfg.get("ssao_enabled", true)):
		env.ssao_enabled = true
		env.ssao_radius = 0.85
		env.ssao_intensity = float(style_cfg.get("ssao_intensity", 0.65))

	if bool(render_cfg.get("glow_enabled", true)):
		env.glow_enabled = true
		env.glow_bloom = minf(0.05, float(style_cfg.get("bloom_intensity", 0.04)))
		env.glow_hdr_threshold = 1.65
		env.glow_intensity = 0.25

	env.adjustment_enabled = true
	env.adjustment_saturation = float(style_cfg.get("saturation", 1.10))
	env.adjustment_contrast = float(style_cfg.get("contrast", 1.05))

	# Atmospheric depth haze only where appropriate (never wash out suburban/outdoor foreground!)
	if env_id == "haunted_house" or style_cfg.get("style_id", "") == "spooky_cartoons":
		env.fog_enabled = true
		env.fog_light_color = Color.html("#312E81")
		env.fog_density = 0.028
	elif is_outdoor:
		env.fog_enabled = false

	world_env.environment = env
	add_child(world_env)

	# Three-Point Studio Light Rig: Key + Cool Fill + Specular Rim Backlight
	var key_light := DirectionalLight3D.new()
	key_light.rotation_degrees = Vector3(-52.0, 28.0, 0.0)
	key_light.light_energy = base_key_energy
	key_light.shadow_enabled = true
	key_light.shadow_blur = 1.8
	add_child(key_light)

	var fill_light := DirectionalLight3D.new()
	fill_light.rotation_degrees = Vector3(-30.0, -135.0, 0.0)
	fill_light.light_energy = 0.44
	fill_light.light_color = Color.html("#DBEAFE")
	add_child(fill_light)

	var rim_light := DirectionalLight3D.new()
	rim_light.rotation_degrees = Vector3(-22.0, 165.0, 0.0)
	var rim_energy := float(style_cfg.get("rim_energy", 0.85))
	rim_light.light_energy = rim_energy
	rim_light.light_color = Color.html("#E0F2FE")
	add_child(rim_light)

	var canvas := CanvasLayer.new()
	add_child(canvas)
	var fade_rect := ColorRect.new()
	fade_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	fade_rect.color = Color(0, 0, 0, 0)
	canvas.add_child(fade_rect)

	vfx_manager = VfxManagerScript.new()
	add_child(vfx_manager)
	vfx_manager.setup(world_env, key_light, fill_light, rim_light, fade_rect, rim_energy)


func _setup_environment() -> void:
	env_builder = EnvironmentBuilderScript.new()
	add_child(env_builder)
	var env_id := str(manifest.get("environment", "classroom"))
	var env_cfg: Dictionary = manifest.get("environment_config", {})
	var seed_val := int(manifest.get("random_seed", 42))
	env_builder.build(env_id, env_cfg, seed_val)

	crowd_manager = CrowdManagerScript.new()
	add_child(crowd_manager)
	var crowd_cfg: Dictionary = manifest.get("crowd", {})
	if crowd_cfg.is_empty() and env_id in ["school_auditorium", "theater_stage"]:
		crowd_cfg = {"count": 48, "layout": "auditorium"}
	if not crowd_cfg.is_empty():
		crowd_manager.setup(crowd_cfg, env_id, seed_val)

	veh_animal_builder = VehicleAnimalScript.new()
	add_child(veh_animal_builder)
	veh_animal_builder.setup(
		manifest.get("vehicle_tracks", []),
		manifest.get("animal_tracks", []),
		env_id,
		seed_val
	)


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
	var w := float(manifest.get("width", 1080))
	var h := float(manifest.get("height", 1920))
	cam_director.aspect_ratio_mode = "3:4" if absf((w / maxf(1.0, h)) - 0.75) < 0.08 else "9:16"


func _apply_frame(t: float) -> void:
	var anim_tracks: Array = manifest.get("animation_tracks", [])
	var expr_tracks: Array = manifest.get("expression_tracks", [])
	var reaction_tracks: Array = manifest.get("reaction_tracks", [])
	var dialogue_tracks: Array = manifest.get("dialogue_tracks", [])
	var camera_tracks: Array = manifest.get("camera_tracks", [])
	var lighting_tracks: Array = manifest.get("lighting_tracks", [])
	var vfx_tracks: Array = manifest.get("vfx_tracks", [])
	var transitions: Array = manifest.get("transitions", [])

	var speaker_id := ""
	var lip_amp := 0.0
	var active_viseme := "rest"
	for d in dialogue_tracks:
		var ds := float(d.get("start_sec", 0.0))
		var de := float(d.get("end_sec", 0.0))
		if t >= ds and t <= de:
			speaker_id = str(d.get("character", ""))
			var vframes: Array = d.get("viseme_frames", [])
			if not vframes.is_empty():
				var v_idx := clampi(int(round((t - ds) * float(fps))), 0, vframes.size() - 1)
				var vf: Dictionary = vframes[v_idx]
				active_viseme = str(vf.get("shape", "AA"))
				lip_amp = float(vf.get("openness", 0.5))
			else:
				var frames: Array = d.get("lip_sync_frames", [])
				if not frames.is_empty():
					var idx := clampi(int(round((t - ds) * float(fps))), 0, frames.size() - 1)
					lip_amp = float(frames[idx])
					active_viseme = "AA" if lip_amp > 0.35 else "EE"
				else:
					lip_amp = 0.25 + 0.65 * absf(sin((t - ds) * 14.0))
					active_viseme = "AA"
			break

	for cid in characters.keys():
		var ch: Node3D = characters[cid]
		var anim := "idle"
		var anim_intensity := 1.0
		var target_pos: Vector3 = ch.current_pos
		var target_char_id := ""
		var has_target_pos := false

		for a in anim_tracks:
			if str(a.get("character", "")) == cid and t >= float(a.get("start_sec", 0.0)) and t <= float(a.get("end_sec", 0.0)):
				anim = str(a.get("animation", "idle"))
				anim_intensity = float(a.get("intensity", 1.0))
				target_char_id = str(a.get("target_character", ""))
				if a.get("target_position") != null:
					var tp: Array = a.get("target_position")
					if tp.size() == 3:
						target_pos = Vector3(float(tp[0]), float(tp[1]), float(tp[2]))
						has_target_pos = true
				break

		var expr := "neutral"
		var has_explicit_expr := false
		for ex in expr_tracks:
			if str(ex.get("character", "")) == cid and t >= float(ex.get("start_sec", 0.0)) and t <= float(ex.get("end_sec", 0.0)):
				expr = str(ex.get("expression", "neutral"))
				has_explicit_expr = true
				break

		var listener_gest := ""
		var react_look_id := ""
		for rx in reaction_tracks:
			if str(rx.get("character", "")) == cid and t >= float(rx.get("start_sec", 0.0)) and t <= float(rx.get("end_sec", 0.0)):
				if not has_explicit_expr:
					expr = str(rx.get("expression", "neutral"))
				listener_gest = str(rx.get("gesture", ""))
				react_look_id = str(rx.get("look_at_character", ""))
				if anim == "idle" and listener_gest in ["facepalm", "shrug", "stare_disbelief", "double_take", "recoil_shock", "laugh", "panic", "frustration", "wave", "sarcastic_reaction"]:
					anim = listener_gest
				break

		var transform_name := "none"
		var transform_color := ""
		var tf_tracks: Array = manifest.get("transformation_tracks", [])
		for tf in tf_tracks:
			if str(tf.get("character", "")) == cid and t >= float(tf.get("start_sec", 0.0)) and t <= float(tf.get("end_sec", 0.0)):
				transform_name = str(tf.get("transformation", tf.get("state", "none")))
				transform_color = str(tf.get("color", ""))
				break

		var held_prop := ""
		var prop_tracks: Array = manifest.get("prop_tracks", [])
		for pr in prop_tracks:
			if str(pr.get("character", "")) == cid and t >= float(pr.get("start_sec", 0.0)) and t <= float(pr.get("end_sec", 0.0)):
				held_prop = str(pr.get("prop", pr.get("prop_id", "")))
				break

		var look_pos := Vector3(0.0, 1.4, 2.0)
		var has_look := false
		if not target_char_id.is_empty() and characters.has(target_char_id):
			look_pos = characters[target_char_id].position + Vector3(0.0, 1.45, 0.0)
			has_look = true
		elif not react_look_id.is_empty() and characters.has(react_look_id):
			look_pos = characters[react_look_id].position + Vector3(0.0, 1.45, 0.0)
			has_look = true
		elif not speaker_id.is_empty() and speaker_id != cid and characters.has(speaker_id):
			look_pos = characters[speaker_id].position + Vector3(0.0, 1.45, 0.0)
			has_look = true
		elif has_target_pos:
			look_pos = target_pos + Vector3(0.0, 1.45, 0.0)
			has_look = true

		var ext_narr := false
		var nar_tracks: Array = manifest.get("narration_tracks", [])
		for nr in nar_tracks:
			if t >= float(nr.get("start_sec", 0.0)) and t <= float(nr.get("end_sec", 0.0)):
				ext_narr = true
				break

		ch.update_state(
			t,
			anim,
			expr,
			lip_amp,
			speaker_id == cid,
			target_pos,
			look_pos,
			has_look,
			active_viseme if speaker_id == cid else "rest",
			anim_intensity,
			listener_gest,
			transform_name,
			transform_color,
			held_prop,
			ext_narr and (speaker_id != cid)
		)

	var active_shot: Dictionary = {"shot_type": "wide_shot", "start_sec": 0.0, "end_sec": total_duration_sec}
	for c in camera_tracks:
		if t >= float(c.get("start_sec", 0.0)) and t <= float(c.get("end_sec", 0.0)):
			active_shot = c
			break

	var style_cfg: Dictionary = manifest.get("visual_style", {})
	var skip_fades := bool(style_cfg.get("skip_edge_fades", false))
	cam_director.update_camera(t, active_shot, characters, env_builder.room_bounds)
	vfx_manager.update_lighting(t, lighting_tracks, base_ambient_color, base_ambient_energy, base_key_energy, vfx_tracks)
	vfx_manager.update_transitions(t, total_duration_sec, transitions, vfx_tracks, skip_fades)
	vfx_manager.update_vfx(t, vfx_tracks, characters)

	if crowd_manager != null:
		var crowd_beh := str(manifest.get("crowd", {}).get("behavior", "watching"))
		for cr in manifest.get("crowd_tracks", []):
			if t >= float(cr.get("start_sec", 0.0)) and t <= float(cr.get("end_sec", 0.0)):
				crowd_beh = str(cr.get("behavior", crowd_beh))
				break
		var focus_p := Vector3(0.0, 1.2, -1.8)
		var first_tid := str(active_shot.get("target_character", ""))
		if not first_tid.is_empty() and characters.has(first_tid):
			focus_p = characters[first_tid].position
		crowd_manager.update(t, crowd_beh, focus_p)
	if veh_animal_builder != null:
		veh_animal_builder.update(t)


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
