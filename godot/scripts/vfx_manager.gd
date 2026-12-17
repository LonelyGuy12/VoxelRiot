class_name VfxManager
extends Node3D

const MeshUtils = preload("res://scripts/mesh_utils.gd")

## VoxelRiot 2.0 Lighting, Rim/Fill Grading, Transitions & Stylized 3D VFX Controller.

var world_env: WorldEnvironment
var key_light: DirectionalLight3D
var fill_light: DirectionalLight3D
var rim_light: DirectionalLight3D
var fade_overlay: ColorRect
var active_vfx_nodes: Dictionary = {}
var base_rim_energy: float = 0.85


func setup(
	env_node: WorldEnvironment,
	key: DirectionalLight3D,
	fill: DirectionalLight3D,
	rim: DirectionalLight3D,
	fade_rect: ColorRect,
	rim_energy: float = 0.85
) -> void:
	world_env = env_node
	key_light = key
	fill_light = fill
	rim_light = rim
	fade_overlay = fade_rect
	base_rim_energy = rim_energy


func update_lighting(t: float, lighting_tracks: Array, base_ambient: Color, base_ambient_e: float, base_key_e: float) -> void:
	var preset := "normal"
	var amb_e := base_ambient_e
	var key_e := base_key_e
	var rim_e := base_rim_energy
	var tint := base_ambient

	for track in lighting_tracks:
		var s := float(track.get("start_sec", 0.0))
		var e := float(track.get("end_sec", 999.0))
		if t >= s and t <= e:
			preset = str(track.get("preset", "normal"))
			amb_e = float(track.get("ambient_energy", base_ambient_e))
			key_e = float(track.get("key_energy", base_key_e))
			tint = Color.html(str(track.get("tint_hex", "#FFFFFF")))
			break

	match preset:
		"bright_comedy", "daylight":
			amb_e *= 1.12
			key_e *= 1.18
			tint = Color.html("#FFFBEB")
		"cozy_indoor":
			tint = Color.html("#FDE68A")
			amb_e *= 1.05
		"nighttime":
			amb_e *= 0.48
			key_e *= 0.65
			rim_e *= 1.25
			tint = Color.html("#93C5FD")
		"horror_comedy":
			amb_e *= 0.55
			key_e *= 0.62
			rim_e *= 1.45
			tint = Color.html("#A5B4FC")
		"dramatic_dim", "dramatic_confrontation":
			amb_e *= 0.46
			key_e *= 0.78
			rim_e *= 1.35
		"emotional", "dream_sequence":
			tint = Color.html("#E9D5FF") if preset == "dream_sequence" else Color.html("#BAE6FD")
			rim_e *= 1.2
		"sci_fi":
			tint = Color.html("#67E8F9")
			rim_e *= 1.3
		"alarm_red":
			var pulse := 0.5 + 0.5 * sin(t * 9.0)
			tint = Color.html("#EF4444").lerp(Color.WHITE, 0.35 * (1.0 - pulse))
		"glitch_neon":
			tint = Color.html("#22D3EE") if int(t * 10.0) % 2 == 0 else Color.html("#A855F7")
			amb_e *= 1.12
			rim_e *= 1.5
		"warm_sunset":
			tint = Color.html("#FDBA74")

	if world_env and world_env.environment:
		world_env.environment.ambient_light_color = tint
		world_env.environment.ambient_light_energy = amb_e
	if key_light:
		key_light.light_energy = key_e
		key_light.light_color = tint.lerp(Color.WHITE, 0.42)
	if rim_light:
		rim_light.light_energy = rim_e
		rim_light.light_color = tint.lerp(Color.html("#E0F2FE"), 0.55)


func update_transitions(t: float, total_duration: float, transitions: Array) -> void:
	if fade_overlay == null:
		return
	var alpha := 0.0
	if t < 0.28:
		alpha = lerpf(1.0, 0.0, t / 0.28)
	elif t > total_duration - 0.32:
		alpha = lerpf(0.0, 1.0, clampf((t - (total_duration - 0.32)) / 0.32, 0.0, 1.0))

	for tr in transitions:
		var ts := float(tr.get("time_sec", -10.0))
		var dur := maxf(0.1, float(tr.get("duration_sec", 0.25)))
		var ttype := str(tr.get("transition_type", "cut"))
		if ttype == "glitch_cut" and absf(t - ts) < dur * 0.5:
			fade_overlay.color = Color(0.1, 0.9, 1.0, 0.28)
			return

	fade_overlay.color = Color(0.03, 0.03, 0.06, clampf(alpha, 0.0, 1.0))


func update_vfx(t: float, vfx_tracks: Array, characters: Dictionary) -> void:
	var needed_keys: Dictionary = {}
	for i in range(vfx_tracks.size()):
		var cue: Dictionary = vfx_tracks[i]
		var s := float(cue.get("start_sec", 0.0))
		var e := float(cue.get("end_sec", 0.0))
		var vtype := str(cue.get("vfx_type", "none"))
		if vtype == "none" or t < s or t > e:
			continue
		var key := str(i)
		needed_keys[key] = true
		var target_id := str(cue.get("target_character", ""))
		var target_char: Node3D = characters.get(target_id, null)
		var vfx_height := 1.15 if vtype in ["impact_stars", "dust_puff", "spooky_mist"] else 2.28
		var base_pos := target_char.position + Vector3(0.0, vfx_height, 0.0) if target_char else Vector3(0.0, 2.0, 0.0)

		if not active_vfx_nodes.has(key):
			active_vfx_nodes[key] = _spawn_vfx_mesh(vtype)
		var node: Node3D = active_vfx_nodes[key]
		node.visible = true
		node.position = base_pos + Vector3(0.0, sin((t - s) * 10.0) * 0.08, 0.0)
		node.rotation.y = (t - s) * 3.5

	for key in active_vfx_nodes.keys():
		if not needed_keys.has(key):
			var node: Node3D = active_vfx_nodes[key]
			node.queue_free()
			active_vfx_nodes.erase(key)


func _spawn_vfx_mesh(vtype: String) -> Node3D:
	var holder := Node3D.new()
	add_child(holder)
	var mat := StandardMaterial3D.new()
	mat.emission_enabled = true
	mat.emission_energy_multiplier = 0.90

	match vtype:
		"exclamation_pop":
			mat.albedo_color = Color.html("#EF4444")
			mat.emission = Color.html("#EF4444")
			_add_part(holder, Vector3(0.11, 0.36, 0.11), Vector3(0.0, 0.14, 0.0), mat)
			_add_part(holder, Vector3(0.11, 0.11, 0.11), Vector3(0.0, -0.14, 0.0), mat)
		"question_pop":
			mat.albedo_color = Color.html("#FACC15")
			mat.emission = Color.html("#FACC15")
			_add_part(holder, Vector3(0.24, 0.10, 0.10), Vector3(0.0, 0.25, 0.0), mat)
			_add_part(holder, Vector3(0.10, 0.22, 0.10), Vector3(0.07, 0.12, 0.0), mat)
			_add_part(holder, Vector3(0.10, 0.10, 0.10), Vector3(0.0, -0.06, 0.0), mat)
		"sweat_drop":
			mat.albedo_color = Color.html("#38BDF8")
			mat.emission = Color.html("#38BDF8")
			_add_part(holder, Vector3(0.12, 0.22, 0.12), Vector3(0.32, -0.25, 0.0), mat)
		"impact_stars", "dust_puff", "sparkle_pop":
			mat.albedo_color = Color.html("#FBBF24") if vtype != "dust_puff" else Color.html("#E2E8F0")
			mat.emission = mat.albedo_color
			for idx in range(4):
				var a := float(idx) * PI * 0.5
				_add_part(holder, Vector3(0.14, 0.14, 0.14), Vector3(cos(a) * 0.38, -0.55 if vtype != "sparkle_pop" else 0.15, sin(a) * 0.38), mat)
		"spooky_mist":
			mat.albedo_color = Color.html("#A855F7")
			mat.emission = Color.html("#A855F7")
			for idx in range(3):
				_add_part(holder, Vector3(0.22, 0.12, 0.22), Vector3(float(idx - 1) * 0.34, -0.7, 0.0), mat)
		_:
			mat.albedo_color = Color.html("#22D3EE")
			mat.emission = Color.html("#22D3EE")
			for idx in range(3):
				_add_part(holder, Vector3(0.14, 0.14, 0.14), Vector3(float(idx - 1) * 0.24, 0.0, 0.0), mat)
	return holder


func _add_part(parent: Node3D, sz: Vector3, pos: Vector3, mat: Material) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = MeshUtils.get_beveled_box(sz, 0.015)
	mi.position = pos
	mi.material_override = mat
	parent.add_child(mi)
