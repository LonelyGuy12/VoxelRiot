extends Node3D

const MeshUtils = preload("res://scripts/mesh_utils.gd")
const TexLoader = preload("res://scripts/texture_loader.gd")

## VoxelRiot 3.0 Scalable Background NPC & Auditorium Crowd Simulator
## Renders up to 300+ background characters via GPU MultiMeshInstance3D batching
## in 4 draw calls plus up to 12 featured front-row stylized spectators with crisp faces.

var _head_mm: MultiMesh
var _torso_mm: MultiMesh
var _legs_mm: MultiMesh
var _hair_mm: MultiMesh
var _count: int = 0
var _crowd_mode: String = "auditorium"
var _base_positions: PackedVector3Array = PackedVector3Array()
var _base_yaws: PackedFloat32Array = PackedFloat32Array()
var _phases: PackedFloat32Array = PackedFloat32Array()
var _seated: PackedByteArray = PackedByteArray()
var _featured_faces: Array[Node3D] = []


func setup(crowd_cfg: Dictionary, env_id: String, seed_val: int = 42) -> void:
	clear()
	var req_count := clampi(int(crowd_cfg.get("count", 0)), 0, 320)
	if req_count <= 0:
		return

	_count = req_count
	var layout := str(crowd_cfg.get("layout", ""))
	if layout.is_empty():
		_crowd_mode = "auditorium" if env_id in ["school_auditorium", "theater_stage"] else "street_plaza"
	else:
		_crowd_mode = layout

	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val + 991

	_head_mm = _init_multimesh(MeshUtils.get_beveled_box(Vector3(0.52, 0.50, 0.48), 0.055), _count)
	_torso_mm = _init_multimesh(MeshUtils.get_beveled_box(Vector3(0.60, 0.66, 0.34), 0.04), _count)
	_legs_mm = _init_multimesh(MeshUtils.get_beveled_box(Vector3(0.54, 0.68, 0.30), 0.03), _count)
	_hair_mm = _init_multimesh(MeshUtils.get_beveled_box(Vector3(0.58, 0.16, 0.54), 0.04), _count)

	var skin_palette := ["#F3C69F", "#C68B59", "#ECC092", "#8D5524", "#F5D0B5"]
	var shirt_palette := ["#EAB308", "#2563EB", "#DC2626", "#16A34A", "#9333EA", "#0D9488", "#F97316", "#EC4899"]
	var pants_palette := ["#1E3A8A", "#1E293B", "#334155", "#0F172A"]
	var hair_palette := ["#1E293B", "#4A2E1B", "#6B7280", "#7C2D12", "#D97706", "#0F172A"]

	_base_positions.resize(_count)
	_base_yaws.resize(_count)
	_phases.resize(_count)
	_seated.resize(_count)

	var seat_mat := StandardMaterial3D.new()
	seat_mat.albedo_color = Color.html("#7F1D1D")
	seat_mat.roughness = 0.72

	var cols := 8 if _crowd_mode == "auditorium" else 8
	for i in range(_count):
		var pos := Vector3.ZERO
		var yaw := 0.0
		var is_sat := 0
		if _crowd_mode == "auditorium":
			var row := i / cols
			var col := i % cols
			var side_sign := -1.0 if col < (cols / 2) else 1.0
			var side_idx := (cols / 2 - 1 - col) if col < (cols / 2) else (col - cols / 2)
			# Stepped theater seating rows on left/right sides behind hero stage/aisle
			var x := side_sign * (1.25 + float(side_idx) * 0.78) + rng.randf_range(-0.04, 0.04)
			var z := -1.15 - float(row) * 0.88
			var y := 0.14 + float(row) * 0.30
			pos = Vector3(x, y, z)
			yaw = 0.0
			is_sat = 1
			if row < 4 and i < 40:
				var seat := MeshInstance3D.new()
				seat.mesh = MeshUtils.get_beveled_box(Vector3(0.66, 0.62, 0.50), 0.03)
				seat.material_override = seat_mat
				seat.position = Vector3(x, y + 0.31, z - 0.18)
				add_child(seat)
		else:
			var side := -1.0 if i % 2 == 0 else 1.0
			var x := side * rng.randf_range(1.75, 4.0)
			var z := rng.randf_range(-2.6, 1.4)
			pos = Vector3(x, 0.0, z)
			yaw = -side * 0.45 + rng.randf_range(-0.2, 0.2)

		_base_positions[i] = pos
		_base_yaws[i] = yaw
		_phases[i] = rng.randf_range(0.0, TAU)
		_seated[i] = is_sat

		_head_mm.set_instance_color(i, Color.html(skin_palette[rng.randi() % skin_palette.size()]))
		_torso_mm.set_instance_color(i, Color.html(shirt_palette[rng.randi() % shirt_palette.size()]))
		_legs_mm.set_instance_color(i, Color.html(pants_palette[rng.randi() % pants_palette.size()]))
		_hair_mm.set_instance_color(i, Color.html(hair_palette[rng.randi() % hair_palette.size()]))

		# Crisp face decals centered directly on head box (0, y_head, +0.246) facing camera!
		if i < 16:
			var f_holder := Node3D.new()
			var f_mat := StandardMaterial3D.new()
			f_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			f_mat.albedo_texture = TexLoader.load_tex("faces/eyes_bright.png")
			f_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			var mq_mat := StandardMaterial3D.new()
			mq_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			mq_mat.albedo_texture = TexLoader.load_tex("faces/mouth_happy.png")
			mq_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

			var eq := MeshInstance3D.new()
			var q := QuadMesh.new()
			q.size = Vector2(0.40, 0.20)
			eq.mesh = q
			eq.material_override = f_mat
			eq.position = Vector3(0.0, 0.03, 0.246)
			f_holder.add_child(eq)

			var mq := MeshInstance3D.new()
			var q2 := QuadMesh.new()
			q2.size = Vector2(0.32, 0.16)
			mq.mesh = q2
			mq.material_override = mq_mat
			mq.position = Vector3(0.0, -0.11, 0.247)
			f_holder.add_child(mq)

			var y_base := 0.44 if is_sat == 1 else 0.98
			f_holder.position = pos + Vector3(0.0, y_base + 0.62, 0.0)
			f_holder.rotation.y = yaw
			add_child(f_holder)
			_featured_faces.append(f_holder)

	update(0.0, "watching", Vector3.ZERO)


func _init_multimesh(mesh: Mesh, count: int) -> MultiMesh:
	var mmi := MultiMeshInstance3D.new()
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = mesh
	mm.instance_count = count
	mmi.multimesh = mm

	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.roughness = 0.68
	mmi.material_override = mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)
	return mm


func clear() -> void:
	for c in get_children():
		c.queue_free()
	_featured_faces.clear()
	_head_mm = null
	_torso_mm = null
	_legs_mm = null
	_hair_mm = null
	_count = 0


func update(t: float, behavior: String = "watching", focus_pos: Vector3 = Vector3.ZERO) -> void:
	if _count <= 0 or _head_mm == null:
		return

	var hop_amp := 0.0
	var sway_freq := 2.4
	var sway_amp := 0.05
	var jump_freq := 8.0
	match behavior:
		"cheering", "clapping", "laughing":
			hop_amp = 0.14 if behavior != "clapping" else 0.06
			sway_freq = 7.0
			sway_amp = 0.12
		"surprised":
			hop_amp = 0.08
			sway_freq = 12.0
			sway_amp = 0.04
		"fleeing":
			hop_amp = 0.16
			sway_freq = 14.0
			sway_amp = 0.18
		"talking", "walking":
			hop_amp = 0.04
			sway_freq = 4.2
			sway_amp = 0.09
		_:
			hop_amp = 0.02
			sway_freq = 2.0
			sway_amp = 0.03

	for i in range(_count):
		var bp := _base_positions[i]
		var ph := _phases[i]
		var yaw := _base_yaws[i]
		if behavior == "looking" or behavior == "surprised":
			var to_f := focus_pos - bp
			to_f.y = 0.0
			if to_f.length() > 0.2:
				yaw = atan2(to_f.x, to_f.z)
		elif behavior == "fleeing":
			bp.x += signf(bp.x if absf(bp.x) > 0.1 else 1.0) * fmod(t * 2.2 + ph, 4.0)

		var bounce := absf(sin(t * jump_freq + ph)) * hop_amp
		var lean := sin(t * sway_freq + ph) * sway_amp
		var y_base := 0.44 if _seated[i] == 1 else 0.98
		var body_pos := bp + Vector3(0.0, y_base + bounce, 0.0)

		var leg_basis := Basis(Vector3.UP, yaw)
		_legs_mm.set_instance_transform(i, Transform3D(leg_basis, bp + Vector3(0.0, 0.22 if _seated[i] == 1 else 0.34, 0.0)))

		var body_basis := Basis(Vector3.UP, yaw) * Basis(Vector3(0.0, 0.0, 1.0), lean)
		_torso_mm.set_instance_transform(i, Transform3D(body_basis, body_pos))

		var head_pos := body_pos + Vector3(0.0, 0.62, 0.0)
		var head_basis := Basis(Vector3.UP, yaw) * Basis(Vector3(1.0, 0.0, 0.0), sin(t * sway_freq + ph) * 0.06)
		_head_mm.set_instance_transform(i, Transform3D(head_basis, head_pos))
		_hair_mm.set_instance_transform(i, Transform3D(head_basis, head_pos + Vector3(0.0, 0.27, 0.0)))

		if i < _featured_faces.size():
			_featured_faces[i].position = head_pos
			_featured_faces[i].rotation.y = yaw
