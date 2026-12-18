class_name VfxManager
extends Node3D

const MeshUtils = preload("res://scripts/mesh_utils.gd")

## VoxelRiot 3.0 Stylized 3D & Machinima Visual Effects Engine (28+ Effects):
## - Concentric vertical energy pillars, spiky radial comic bursts, jagged lightning bolts
## - Radiating ground cracks, tumbling debris cubes, concentric Wi-Fi waves & signal bars
## - Shockwave rings, magical sparkles, smoke, cartoon explosions, speed lines, safe flashes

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


func update_lighting(
	t: float,
	lighting_tracks: Array,
	base_ambient: Color,
	base_ambient_e: float,
	base_key_e: float,
	vfx_tracks: Array = []
) -> void:
	var preset := "normal"
	var amb_e := base_ambient_e
	var key_e := base_key_e
	var rim_e := base_rim_energy
	var tint := base_ambient

	for track in lighting_tracks:
		var s := float(track.get("start_sec", 0.0))
		var e := float(track.get("end_sec", 999.0))
		if t >= s and t <= e:
			preset = str(track.get("preset", track.get("lighting", "normal")))
			amb_e = float(track.get("ambient_energy", base_ambient_e))
			key_e = float(track.get("key_energy", base_key_e))
			tint = Color.html(str(track.get("tint_hex", "#FFFFFF")))
			break

	match preset:
		"bright_comedy", "daylight":
			amb_e *= 1.12
			key_e *= 1.16
			tint = Color.html("#FFFBEB")
		"cozy_indoor":
			tint = Color.html("#FDE68A")
			amb_e *= 1.05
		"nighttime":
			amb_e *= 0.96
			key_e *= 0.98
			rim_e *= 1.25
			tint = Color.html("#E2E8F0")
		"horror_comedy":
			amb_e *= 0.55
			key_e *= 0.62
			rim_e *= 1.45
			tint = Color.html("#A5B4FC")
		"dramatic_dim", "dramatic_confrontation", "blackout":
			amb_e *= 0.22 if preset == "blackout" else 0.45
			key_e *= 0.35 if preset == "blackout" else 0.78
			rim_e *= 1.45
		"emotional", "dream_sequence":
			tint = Color.html("#E9D5FF") if preset == "dream_sequence" else Color.html("#BAE6FD")
			rim_e *= 1.2
		"sci_fi":
			tint = Color.html("#67E8F9")
			rim_e *= 1.3
		"alarm_red":
			var pulse := 0.5 + 0.5 * sin(t * 7.0)
			tint = Color.html("#EF4444").lerp(Color.WHITE, 0.38 * (1.0 - pulse))
		"glitch_neon":
			tint = Color.html("#22D3EE") if int(t * 6.0) % 2 == 0 else Color.html("#A855F7")
			amb_e *= 1.10
			rim_e *= 1.45
		"warm_sunset":
			tint = Color.html("#FDBA74")

	# Check environmental blackout / lighting_shift cues in VFX tracks
	for cue in vfx_tracks:
		var vtype := str(cue.get("vfx_type", cue.get("type", "")))
		var s := float(cue.get("start_sec", cue.get("start", 0.0)))
		var e := float(cue.get("end_sec", s + float(cue.get("duration", 1.0))))
		if t >= s and t <= e:
			if vtype == "blackout":
				amb_e *= 0.14
				key_e *= 0.20
				rim_e *= 1.6
			elif vtype == "lighting_shift":
				var col_hex := str(cue.get("color", "#67E8F9"))
				tint = Color.html(col_hex)
				rim_e *= 1.35

	if world_env and world_env.environment:
		world_env.environment.ambient_light_color = tint
		world_env.environment.ambient_light_energy = amb_e
	if key_light:
		key_light.light_energy = key_e
		key_light.light_color = tint.lerp(Color.WHITE, 0.42)
	if rim_light:
		rim_light.light_energy = rim_e
		rim_light.light_color = tint.lerp(Color.html("#E0F2FE"), 0.55)


func update_transitions(
	t: float,
	total_duration: float,
	transitions: Array,
	vfx_tracks: Array = [],
	skip_edge_fades: bool = false
) -> void:
	if fade_overlay == null:
		return
	var alpha := 0.0
	var overlay_color := Color(0.03, 0.03, 0.06, 0.0)

	if not skip_edge_fades:
		if t < 0.24:
			alpha = lerpf(1.0, 0.0, t / 0.24)
		elif t > total_duration - 0.28:
			alpha = lerpf(0.0, 1.0, clampf((t - (total_duration - 0.28)) / 0.28, 0.0, 1.0))

	# Smooth, photo-safe exponential transformation / screen flash
	for cue in vfx_tracks:
		var vtype := str(cue.get("vfx_type", cue.get("type", "")))
		if vtype in ["transformation_flash", "screen_flash"]:
			var s := float(cue.get("start_sec", cue.get("start", 0.0)))
			var dt := t - s
			if dt >= 0.0 and dt < 0.35:
				var f := exp(-dt * 10.5) * 0.65
				var col_hex := str(cue.get("color", "#FFFFFF"))
				var fc := Color.html(col_hex)
				fade_overlay.color = Color(fc.r, fc.g, fc.b, clampf(f, 0.0, 0.72))
				return

	for tr in transitions:
		var ts := float(tr.get("time_sec", -10.0))
		var dur := maxf(0.1, float(tr.get("duration_sec", 0.25)))
		var ttype := str(tr.get("transition_type", "cut"))
		if ttype == "glitch_cut" and absf(t - ts) < dur * 0.5:
			fade_overlay.color = Color(0.1, 0.9, 1.0, 0.28)
			return

	overlay_color.a = clampf(alpha, 0.0, 1.0)
	fade_overlay.color = overlay_color


func update_vfx(t: float, vfx_tracks: Array, characters: Dictionary) -> void:
	var needed_keys: Dictionary = {}
	for i in range(vfx_tracks.size()):
		var cue: Dictionary = vfx_tracks[i]
		var s := float(cue.get("start_sec", cue.get("start", 0.0)))
		var e := float(cue.get("end_sec", s + float(cue.get("duration", 1.5))))
		var vtype := str(cue.get("vfx_type", cue.get("type", "none")))
		if vtype in ["none", "blackout", "lighting_shift", "transformation_flash", "screen_flash", "camera_shake", "glowing_eyes"] or t < s or t > e:
			continue

		var key := str(i) + ":" + vtype
		needed_keys[key] = true
		var target_id := str(cue.get("target_character", cue.get("target", "")))
		var target_char: Node3D = characters.get(target_id, null)
		var color_hex := str(cue.get("color", ""))
		var cue_scale := float(cue.get("scale", 1.0))

		if not active_vfx_nodes.has(key):
			active_vfx_nodes[key] = _spawn_vfx_mesh(vtype, color_hex)
		var node: Node3D = active_vfx_nodes[key]
		node.visible = true

		var rel_t := t - s
		var base_pos := Vector3.ZERO
		if cue.get("position") != null:
			var p: Array = cue.get("position")
			if p.size() == 3:
				base_pos = Vector3(float(p[0]), float(p[1]), float(p[2]))
		elif target_char != null:
			base_pos = target_char.position
		node.position = base_pos
		node.scale = Vector3.ONE * cue_scale

		# Dynamic per-frame animation per VFX archetype
		var cam := get_viewport().get_camera_3d()
		var to_cam_yaw := 0.0
		if cam != null:
			var dx := cam.global_position.x - base_pos.x
			var dz := cam.global_position.z - base_pos.z
			to_cam_yaw = atan2(-dx, -dz)

		match vtype:
			"energy_beam":
				node.position = base_pos
				node.rotation = Vector3(0.0, to_cam_yaw, 0.0)
				var pulse := 1.0 + sin(rel_t * 14.0) * 0.06
				node.scale = Vector3(cue_scale * pulse, cue_scale, cue_scale * pulse)
			"radial_spikes":
				node.position = base_pos + Vector3(0.0, 1.08, 0.0)
				node.rotation = Vector3(0.0, to_cam_yaw, rel_t * 0.85)
				var sp := cue_scale * (1.0 + sin(rel_t * 12.0) * 0.07)
				node.scale = Vector3(sp, sp, sp)
			"lightning", "electricity_arcs":
				node.position = base_pos + Vector3(0.0, 1.05, 0.0)
				node.rotation = Vector3(0.0, to_cam_yaw + sin(rel_t * 24.0) * 0.14, 0.0)
				var j := cue_scale * (0.94 + absf(sin(rel_t * 25.0)) * 0.12)
				node.scale = Vector3(j, j, j)
			"ground_cracks":
				node.position = Vector3(base_pos.x, 0.015, base_pos.z)
				var grow := minf(1.0, rel_t * 5.0) * cue_scale
				node.scale = Vector3(grow, 1.0, grow)
			"floating_debris":
				node.position = base_pos
				var kids := node.get_children()
				for k_i in range(kids.size()):
					var ch: Node3D = kids[k_i]
					var ang := rel_t * 1.9 + float(k_i) * (TAU / maxf(1.0, float(kids.size())))
					var elev := fmod(0.25 + float(k_i) * 0.35 + rel_t * 0.65, 2.2)
					ch.position = Vector3(cos(ang) * 0.95, elev, sin(ang) * 0.95)
					ch.rotation = Vector3(rel_t * 2.4 + k_i, rel_t * 3.1, ang)
			"wifi_waves", "wifi_bars":
				node.position = base_pos + Vector3(0.0, 2.05, 0.0)
				var bars := node.get_children()
				var step: int = int(rel_t * 4.5) % maxi(1, bars.size())
				for b_i in range(bars.size()):
					bars[b_i].visible = b_i <= step
				node.position.y += sin(rel_t * 5.0) * 0.05
			"energy_shockwave":
				node.position = Vector3(base_pos.x, 0.06, base_pos.z)
				var ring_s := (0.4 + fmod(rel_t * 2.4, 2.2)) * cue_scale
				node.scale = Vector3(ring_s, 1.0, ring_s)
			"cartoon_explosion":
				node.position = base_pos + Vector3(0.0, 0.9, 0.0)
				var ex_s := (0.55 + sin(minf(rel_t * 4.5, PI)) * 1.35) * cue_scale
				node.scale = Vector3(ex_s, ex_s, ex_s)
				node.rotation.y = rel_t * 2.2
			"sparkle_pop", "magical_particles", "confetti_burst", "aura":
				node.position = base_pos + Vector3(0.0, 1.15, 0.0)
				node.rotation.y = rel_t * 3.2
			"exclamation_pop", "question_pop", "question_mark_pop", "sweat_drop":
				node.position = base_pos + Vector3(0.0, 2.28 + sin(rel_t * 9.0) * 0.06, 0.0)
				node.rotation.y = sin(rel_t * 4.0) * 0.2
			_:
				node.position = base_pos + Vector3(0.0, 1.1 + sin(rel_t * 7.0) * 0.08, 0.0)
				node.rotation.y = rel_t * 2.8

	for key in active_vfx_nodes.keys():
		if not needed_keys.has(key):
			var node: Node3D = active_vfx_nodes[key]
			node.queue_free()
			active_vfx_nodes.erase(key)


func _unlit_mat(hex_str: String, emission_energy: float = 2.0, alpha: float = 1.0) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	var c := Color.html(hex_str)
	mat.albedo_color = Color(c.r, c.g, c.b, alpha)
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.emission_enabled = true
	mat.emission = c
	mat.emission_energy_multiplier = emission_energy
	if alpha < 0.99:
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	return mat


func _spawn_vfx_mesh(vtype: String, color_override: String = "") -> Node3D:
	var holder := Node3D.new()
	add_child(holder)

	match vtype:
		"energy_beam":
			var core_c := "#FEF08A" if color_override.is_empty() else color_override
			var mid_c := "#FACC15" if color_override.is_empty() else color_override
			var out_c := "#F97316" if color_override.is_empty() else color_override
			# Oriented BEHIND target along +Z relative to camera vector (-Z points toward camera)
			_add_part(holder, Vector3(0.75, 8.0, 0.14), Vector3(0.0, 4.0, 0.45), _unlit_mat(core_c, 1.85, 0.92))
			_add_part(holder, Vector3(1.18, 8.0, 0.12), Vector3(0.0, 4.0, 0.52), _unlit_mat(mid_c, 1.55, 0.55))
			_add_part(holder, Vector3(1.58, 8.0, 0.10), Vector3(0.0, 4.0, 0.58), _unlit_mat(out_c, 1.35, 0.35))
		"radial_spikes":
			var sc := "#FACC15" if color_override.is_empty() else color_override
			var mc := "#F97316" if color_override.is_empty() else color_override
			var m_inner := _unlit_mat(sc, 1.8)
			var m_outer := _unlit_mat(mc, 1.6)
			for i in range(14):
				var ang := float(i) * (TAU / 14.0)
				var blade_len := 1.48 if i % 2 == 0 else 1.08
				var p := _add_part(holder, Vector3(0.18, blade_len, 0.06), Vector3(cos(ang) * 0.65, sin(ang) * 0.65, 0.38), m_inner if i % 2 == 0 else m_outer)
				p.rotation = Vector3(0.0, 0.0, ang - PI * 0.5)
		"lightning", "electricity_arcs":
			var lc := "#E0F2FE" if color_override.is_empty() else color_override
			var lm := _unlit_mat(lc, 2.8)
			var offsets := [-0.88, 0.88]
			for x_side in offsets:
				var segs := [Vector3(x_side, 2.4, 0.0), Vector3(x_side * 1.15, 1.7, 0.1), Vector3(x_side * 0.78, 1.0, -0.08), Vector3(x_side * 1.1, 0.3, 0.05)]
				for s_i in range(segs.size() - 1):
					var mid: Vector3 = (segs[s_i] + segs[s_i + 1]) * 0.5
					var diff: Vector3 = segs[s_i + 1] - segs[s_i]
					var bar := _add_part(holder, Vector3(0.075, diff.length() + 0.08, 0.075), mid, lm)
					bar.rotation = Vector3(0.0, 0.0, atan2(diff.y, diff.x) - PI * 0.5)
		"ground_cracks":
			var blk := StandardMaterial3D.new()
			blk.albedo_color = Color(0.04, 0.04, 0.05, 1.0)
			blk.roughness = 0.95
			for i in range(8):
				var ang := float(i) * (TAU / 8.0) + 0.2
				var cr := _add_part(holder, Vector3(0.11, 0.02, 1.95), Vector3(cos(ang) * 0.92, 0.01, sin(ang) * 0.92), blk)
				cr.rotation = Vector3(0.0, -ang + PI * 0.5, 0.0)
		"floating_debris":
			var rock := StandardMaterial3D.new()
			rock.albedo_color = Color.html("#5C3D28")
			rock.roughness = 0.92
			for i in range(7):
				_add_part(holder, Vector3(0.18, 0.16, 0.18), Vector3(0.8, 0.3 + i * 0.22, 0.0), rock)
		"wifi_waves", "wifi_bars":
			var wc := "#22D3EE" if color_override.is_empty() else color_override
			var wm := _unlit_mat(wc, 2.6)
			for i in range(4):
				var w := 0.22 + float(i) * 0.16
				_add_part(holder, Vector3(w, 0.07, 0.06), Vector3(0.0, float(i) * 0.15, 0.0), wm)
		"energy_shockwave", "ground_impact":
			var rc := "#38BDF8" if color_override.is_empty() else color_override
			var rm := _unlit_mat(rc, 2.0, 0.72)
			for i in range(12):
				var ang := float(i) * (TAU / 12.0)
				var seg := _add_part(holder, Vector3(0.32, 0.08, 0.10), Vector3(cos(ang) * 0.9, 0.04, sin(ang) * 0.9), rm)
				seg.rotation.y = -ang
		"cartoon_explosion":
			var em1 := _unlit_mat("#FACC15", 2.4)
			var em2 := _unlit_mat("#F97316", 2.2)
			_add_part(holder, Vector3(0.85, 0.85, 0.85), Vector3.ZERO, em1)
			for i in range(6):
				var a := float(i) * (TAU / 6.0)
				_add_part(holder, Vector3(0.45, 0.45, 0.45), Vector3(cos(a) * 0.55, sin(a) * 0.35, sin(a) * 0.45), em2)
		"sparkle_pop":
			var spc := "#FDE047" if color_override.is_empty() else color_override
			var spm := _unlit_mat(spc, 2.6)
			_add_part(holder, Vector3(0.36, 0.08, 0.06), Vector3.ZERO, spm)
			_add_part(holder, Vector3(0.08, 0.36, 0.06), Vector3.ZERO, spm)
		"exclamation_pop":
			var em := _unlit_mat("#EF4444", 1.8)
			_add_part(holder, Vector3(0.11, 0.36, 0.11), Vector3(0.0, 0.14, 0.0), em)
			_add_part(holder, Vector3(0.11, 0.11, 0.11), Vector3(0.0, -0.14, 0.0), em)
		"question_pop", "question_mark_pop":
			var qm := _unlit_mat("#FACC15", 1.8)
			_add_part(holder, Vector3(0.24, 0.10, 0.10), Vector3(0.0, 0.25, 0.0), qm)
			_add_part(holder, Vector3(0.10, 0.22, 0.10), Vector3(0.07, 0.12, 0.0), qm)
			_add_part(holder, Vector3(0.10, 0.10, 0.10), Vector3(0.0, -0.06, 0.0), qm)
		"sweat_drop":
			_add_part(holder, Vector3(0.12, 0.22, 0.12), Vector3(0.32, -0.25, 0.0), _unlit_mat("#38BDF8", 1.6))
		"smoke", "dust", "dust_puff":
			var sm := _unlit_mat("#CBD5E1", 0.3, 0.78)
			for i in range(5):
				var a := float(i) * (TAU / 5.0)
				_add_part(holder, Vector3(0.28, 0.24, 0.28), Vector3(cos(a) * 0.42, -0.5 + float(i) * 0.1, sin(a) * 0.42), sm)
		"confetti_burst", "magical_particles":
			var cols := ["#FACC15", "#38BDF8", "#F472B6", "#4ADE80"]
			for i in range(8):
				var a := float(i) * (TAU / 8.0)
				_add_part(holder, Vector3(0.12, 0.18, 0.03), Vector3(cos(a) * 0.55, 0.2 + float(i % 3) * 0.25, sin(a) * 0.55), _unlit_mat(cols[i % 4], 1.8))
		"speed_lines":
			var slm := _unlit_mat("#F8FAFC" if color_override.is_empty() else color_override, 1.8, 0.7)
			for i in range(8):
				var a := float(i) * (TAU / 8.0)
				_add_part(holder, Vector3(0.05, 0.05, 1.2), Vector3(cos(a) * 1.1, sin(a) * 0.8, 0.0), slm)
		_:
			var ac := "#22D3EE" if color_override.is_empty() else color_override
			var am := _unlit_mat(ac, 1.8)
			for idx in range(4):
				var ang := float(idx) * PI * 0.5
				_add_part(holder, Vector3(0.14, 0.14, 0.14), Vector3(cos(ang) * 0.46, 0.0, sin(ang) * 0.46), am)
	return holder


func _add_part(parent: Node3D, sz: Vector3, pos: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = MeshUtils.get_beveled_box(sz, minf(0.015, minf(sz.x, minf(sz.y, sz.z)) * 0.25))
	mi.position = pos
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi
