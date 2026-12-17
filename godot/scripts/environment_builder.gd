class_name EnvironmentBuilder
extends Node3D

## Procedural blocky low-poly environment generator supporting all 15 presets.
## Exposes room_bounds and obstacles Array[AABB] so CameraDirector prevents clipping.

var room_bounds: AABB = AABB(Vector3(-3.8, 0.3, -3.8), Vector3(7.6, 3.6, 9.6))
var obstacles: Array[AABB] = []
var spawn_points: Dictionary = {}
var camera_presets: Dictionary = {}


func build(env_id: String, env_cfg: Dictionary, seed_val: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val

	var wall_hex := str(env_cfg.get("wall_color", "#E2E8F0"))
	var floor_hex := str(env_cfg.get("floor_color", "#C29B61"))
	var accent_hex := str(env_cfg.get("accent_color", "#166534"))
	var theme := str(env_cfg.get("theme", "school"))
	spawn_points = env_cfg.get("spawn_points", {})
	camera_presets = env_cfg.get("camera_presets", {})

	# Subtle reproducible color variation from seed
	var wall_color := Color.html(wall_hex).lerp(Color.WHITE, rng.randf_range(0.0, 0.08))
	var floor_color := Color.html(floor_hex).lerp(Color.BLACK, rng.randf_range(0.0, 0.06))
	var accent_color := Color.html(accent_hex)

	var is_outdoor := theme == "outdoor"

	# Floor slab
	_add_block(Vector3(10.0, 0.2, 11.0), Vector3(0.0, -0.1, 0.5), floor_color, 0.85, false)

	if not is_outdoor:
		# All 4 walls + Ceiling + baseboard trim so indoor cameras never see empty sky
		_add_block(Vector3(10.0, 4.4, 0.3), Vector3(0.0, 2.2, -4.2), wall_color, 0.9, true)
		_add_block(Vector3(10.0, 4.4, 0.3), Vector3(0.0, 2.2, 6.2), wall_color.darkened(0.03), 0.9, true)
		_add_block(Vector3(0.3, 4.4, 11.0), Vector3(-4.6, 2.2, 1.0), wall_color.darkened(0.05), 0.9, true)
		_add_block(Vector3(0.3, 4.4, 11.0), Vector3(4.6, 2.2, 1.0), wall_color.darkened(0.05), 0.9, true)
		_add_block(Vector3(10.0, 0.2, 11.0), Vector3(0.0, 4.45, 1.0), wall_color.lightened(0.05), 0.95, false)
		_add_block(Vector3(9.4, 0.16, 0.36), Vector3(0.0, 0.08, -4.08), accent_color.darkened(0.3), 0.7, false)
	else:
		# Distant colorful blocky horizon backdrop
		_add_block(Vector3(24.0, 0.2, 24.0), Vector3(0.0, -0.12, 0.0), floor_color.darkened(0.12), 0.95, false)

	match env_id:
		"classroom":
			_build_classroom(accent_color, rng)
		"bedroom":
			_build_bedroom(accent_color, rng)
		"school_corridor":
			_build_corridor(accent_color)
		"living_room":
			_build_living_room(accent_color)
		"supermarket":
			_build_supermarket(accent_color)
		"restaurant":
			_build_restaurant(accent_color)
		"hospital":
			_build_hospital(accent_color)
		"police_station", "prison":
			_build_prison_or_police(accent_color, env_id == "prison")
		"city_street", "park", "playground":
			_build_outdoor_scene(env_id, accent_color, rng)
		"haunted_house":
			_build_haunted_house(accent_color)
		"office":
			_build_office(accent_color)
		"space_station":
			_build_space_station(accent_color)
		_:
			_build_classroom(accent_color, rng)


func _make_mat(color: Color, roughness: float = 0.75, emission_energy: float = 0.0) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = roughness
	if emission_energy > 0.0:
		mat.emission_enabled = true
		mat.emission = color
		mat.emission_energy_multiplier = emission_energy
	return mat


func _add_block(size: Vector3, pos: Vector3, color: Color, roughness: float = 0.75, add_obstacle: bool = true, emission: float = 0.0) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.position = pos
	mi.material_override = _make_mat(color, roughness, emission)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	add_child(mi)
	if add_obstacle:
		obstacles.append(AABB(pos - size * 0.5, size))
	return mi


func _add_desk_and_chair(pos: Vector3, wood_color: Color, metal_color: Color) -> void:
	# Desk top + 4 legs
	_add_block(Vector3(0.95, 0.08, 0.62), pos + Vector3(0.0, 0.72, 0.0), wood_color, 0.65, true)
	for lx in [-0.40, 0.40]:
		for lz in [-0.24, 0.24]:
			_add_block(Vector3(0.06, 0.70, 0.06), pos + Vector3(lx, 0.35, lz), metal_color, 0.5, false)
	# Chair slightly behind desk (+Z)
	var chair_pos := pos + Vector3(0.0, 0.0, 0.52)
	_add_block(Vector3(0.46, 0.06, 0.44), chair_pos + Vector3(0.0, 0.44, 0.0), wood_color.darkened(0.1), 0.7, false)
	_add_block(Vector3(0.46, 0.45, 0.06), chair_pos + Vector3(0.0, 0.68, 0.20), wood_color.darkened(0.1), 0.7, false)
	for cx in [-0.18, 0.18]:
		for cz in [-0.18, 0.18]:
			_add_block(Vector3(0.05, 0.44, 0.05), chair_pos + Vector3(cx, 0.22, cz), metal_color, 0.5, false)


func _build_classroom(accent_color: Color, rng: RandomNumberGenerator) -> void:
	var wood := Color.html("#B45309")
	var dark_wood := Color.html("#78350F")
	var metal := Color.html("#475569")

	# Chalkboard on back wall
	_add_block(Vector3(4.2, 1.85, 0.14), Vector3(0.0, 2.05, -4.02), dark_wood, 0.7, false)
	_add_block(Vector3(3.9, 1.60, 0.16), Vector3(0.0, 2.05, -4.00), accent_color, 0.85, false)
	# Chalk markings & chalk tray
	_add_block(Vector3(3.9, 0.08, 0.22), Vector3(0.0, 1.18, -3.94), dark_wood, 0.6, false)
	_add_block(Vector3(1.4, 0.04, 0.04), Vector3(-0.7, 2.35, -3.91), Color.html("#F8FAFC"), 0.5, false)
	_add_block(Vector3(1.9, 0.04, 0.04), Vector3(0.2, 2.10, -3.91), Color.html("#FEF08A"), 0.5, false)

	# Classroom Door on left wall
	_add_block(Vector3(0.18, 2.35, 1.15), Vector3(-4.42, 1.18, -2.0), dark_wood, 0.7, false)
	_add_block(Vector3(0.22, 0.10, 0.14), Vector3(-4.35, 1.10, -1.55), Color.html("#FACC15"), 0.3, false)

	# Windows on right wall with bright sunlight pane
	for wz in [-1.6, 0.6]:
		_add_block(Vector3(0.16, 1.4, 1.5), Vector3(4.42, 2.0, wz), Color.html("#BAE6FD"), 0.2, false, 0.65)
		_add_block(Vector3(0.20, 0.08, 1.56), Vector3(4.42, 1.3, wz), Color.html("#FFFFFF"), 0.5, false)

	# Wall clock above chalkboard
	_add_block(Vector3(0.46, 0.46, 0.10), Vector3(2.8, 2.85, -4.02), Color.html("#F8FAFC"), 0.4, false)
	_add_block(Vector3(0.04, 0.16, 0.12), Vector3(2.8, 2.91, -3.99), Color.html("#0F172A"), 0.4, false)

	# Teacher desk front-left (leaves center stage clear for character blocking)
	_add_block(Vector3(1.45, 0.76, 0.72), Vector3(-2.15, 0.38, -2.75), dark_wood, 0.68, true)
	_add_block(Vector3(0.32, 0.08, 0.24), Vector3(-1.95, 0.80, -2.70), Color.html("#EF4444"), 0.6, false) # Red textbook
	_add_block(Vector3(0.12, 0.12, 0.12), Vector3(-2.45, 0.82, -2.65), Color.html("#DC2626"), 0.4, false) # Apple

	# Student desks spaced cleanly behind/beside standing characters so sightlines stay clear
	_add_desk_and_chair(Vector3(-2.05, 0.0, 1.35), wood, metal)
	_add_desk_and_chair(Vector3(2.05, 0.0, 1.35), wood, metal)
	# Stack colorful notebooks on desks
	var book_colors := ["#3B82F6", "#22C55E", "#A855F7"]
	_add_block(Vector3(0.28, 0.06, 0.22), Vector3(-2.02, 0.79, 1.32), Color.html(book_colors[rng.randi() % 3]), 0.6, false)
	_add_block(Vector3(0.28, 0.06, 0.22), Vector3(2.02, 0.79, 1.32), Color.html(book_colors[(rng.randi() + 1) % 3]), 0.6, false)

	# Trash bin near back corner
	_add_block(Vector3(0.38, 0.52, 0.38), Vector3(3.4, 0.26, -3.4), metal, 0.6, true)


func _build_bedroom(accent_color: Color, _rng: RandomNumberGenerator) -> void:
	# Cozy Rug
	_add_block(Vector3(3.4, 0.03, 2.8), Vector3(0.0, 0.015, 0.2), accent_color.lightened(0.25), 0.9, false)
	# Bed against left-back corner
	_add_block(Vector3(1.65, 0.42, 2.45), Vector3(-2.8, 0.21, -2.3), Color.html("#78350F"), 0.7, true)
	_add_block(Vector3(1.52, 0.22, 2.30), Vector3(-2.8, 0.52, -2.3), Color.html("#F8FAFC"), 0.85, false)
	_add_block(Vector3(1.54, 0.24, 1.55), Vector3(-2.8, 0.54, -1.9), accent_color, 0.85, false)
	_add_block(Vector3(0.95, 0.16, 0.48), Vector3(-2.8, 0.70, -3.15), Color.html("#FFFFFF"), 0.9, false)
	# Gaming Desk & Glowing Monitor on right
	_add_block(Vector3(1.75, 0.76, 0.78), Vector3(2.2, 0.38, -3.2), Color.html("#1E293B"), 0.5, true)
	_add_block(Vector3(1.15, 0.62, 0.08), Vector3(2.2, 1.15, -3.42), Color.html("#0F172A"), 0.3, false)
	_add_block(Vector3(1.04, 0.52, 0.09), Vector3(2.2, 1.15, -3.40), Color.html("#38BDF8"), 0.2, false, 0.9)
	# Bookshelf + Posters on back wall
	_add_block(Vector3(1.1, 2.1, 0.45), Vector3(-0.6, 1.05, -3.8), Color.html("#92400E"), 0.75, true)
	_add_block(Vector3(0.8, 1.1, 0.04), Vector3(0.8, 2.1, -4.02), Color.html("#EC4899"), 0.6, false)
	# Door
	_add_block(Vector3(0.18, 2.3, 1.1), Vector3(4.42, 1.15, -1.6), Color.html("#78350F"), 0.7, false)


func _build_corridor(accent_color: Color) -> void:
	for i in range(4):
		var x := -2.7 + float(i) * 1.15
		_add_block(Vector3(0.95, 2.3, 0.6), Vector3(x, 1.15, -3.7), accent_color, 0.45, true)
		_add_block(Vector3(0.08, 0.16, 0.64), Vector3(x + 0.32, 1.25, -3.7), Color.html("#CBD5E1"), 0.3, false)
	_add_block(Vector3(1.8, 1.0, 0.08), Vector3(2.5, 1.85, -4.0), Color.html("#F59E0B"), 0.7, false)


func _build_living_room(accent_color: Color) -> void:
	_add_block(Vector3(3.2, 0.03, 2.2), Vector3(0.0, 0.015, 0.0), Color.html("#FDE68A"), 0.9, false)
	_add_block(Vector3(2.6, 0.85, 0.95), Vector3(0.0, 0.42, -2.9), accent_color, 0.8, true)
	_add_block(Vector3(1.3, 0.42, 0.75), Vector3(0.0, 0.21, -0.8), Color.html("#78350F"), 0.65, true)
	_add_block(Vector3(1.6, 0.95, 0.12), Vector3(-2.6, 1.4, -3.8), Color.html("#0F172A"), 0.25, false)


func _build_supermarket(accent_color: Color) -> void:
	for side in [-2.7, 2.7]:
		_add_block(Vector3(1.0, 2.2, 4.4), Vector3(side, 1.1, -1.2), Color.html("#E2E8F0"), 0.6, true)
		for row in range(3):
			_add_block(Vector3(1.06, 0.26, 3.8), Vector3(side, 0.6 + float(row) * 0.62, -1.2), accent_color if row % 2 == 0 else Color.html("#22C55E"), 0.5, false)
	_add_block(Vector3(2.2, 0.95, 0.9), Vector3(0.0, 0.47, -3.0), Color.html("#334155"), 0.5, true)


func _build_restaurant(accent_color: Color) -> void:
	_add_block(Vector3(3.6, 1.05, 0.9), Vector3(0.0, 0.52, -3.2), Color.html("#78350F"), 0.65, true)
	_add_block(Vector3(2.6, 1.1, 0.08), Vector3(0.0, 2.3, -4.02), accent_color, 0.6, false)
	_add_desk_and_chair(Vector3(-1.6, 0.0, 0.4), Color.html("#F8FAFC"), Color.html("#78350F"))
	_add_desk_and_chair(Vector3(1.6, 0.0, 0.4), Color.html("#F8FAFC"), Color.html("#78350F"))


func _build_hospital(accent_color: Color) -> void:
	_add_block(Vector3(1.4, 0.65, 2.2), Vector3(-2.3, 0.32, -2.5), Color.html("#E0F2FE"), 0.5, true)
	_add_block(Vector3(0.8, 1.5, 0.7), Vector3(2.2, 0.75, -2.8), Color.html("#CBD5E1"), 0.4, true)
	_add_block(Vector3(0.7, 0.22, 0.06), Vector3(0.0, 2.3, -4.02), accent_color, 0.5, false)
	_add_block(Vector3(0.22, 0.7, 0.06), Vector3(0.0, 2.3, -4.02), accent_color, 0.5, false)


func _build_prison_or_police(accent_color: Color, is_prison: bool) -> void:
	for x in range(-3, 4):
		_add_block(Vector3(0.08, 3.2, 0.08), Vector3(float(x) * 0.65, 1.6, -3.6), Color.html("#334155"), 0.4, false)
	if is_prison:
		_add_block(Vector3(1.5, 0.45, 2.1), Vector3(-2.5, 0.25, -2.2), Color.html("#475569"), 0.6, true)
		_add_block(Vector3(1.5, 0.2, 2.1), Vector3(-2.5, 1.55, -2.2), Color.html("#475569"), 0.6, false)
	else:
		_add_block(Vector3(2.1, 0.82, 0.9), Vector3(0.0, 0.41, -2.7), Color.html("#334155"), 0.6, true)
		_add_block(Vector3(0.8, 0.8, 0.1), Vector3(2.5, 2.1, -4.0), accent_color, 0.5, false)


func _build_outdoor_scene(env_id: String, accent_color: Color, _rng: RandomNumberGenerator) -> void:
	# Stylized blocky trees / street lamps
	for x in [-3.3, 3.3]:
		if env_id == "city_street":
			_add_block(Vector3(0.18, 3.4, 0.18), Vector3(x, 1.7, -2.8), Color.html("#1E293B"), 0.4, true)
			_add_block(Vector3(0.42, 0.22, 0.42), Vector3(x, 3.4, -2.8), Color.html("#FEF08A"), 0.2, false, 1.4)
		else:
			_add_block(Vector3(0.42, 1.8, 0.42), Vector3(x, 0.9, -2.8), Color.html("#78350F"), 0.8, true)
			_add_block(Vector3(1.6, 1.4, 1.6), Vector3(x, 2.3, -2.8), accent_color, 0.85, false)
	# Bench or Slide
	_add_block(Vector3(1.8, 0.45, 0.6), Vector3(0.0, 0.22, -2.6), Color.html("#B45309"), 0.7, true)


func _build_haunted_house(accent_color: Color) -> void:
	_add_block(Vector3(1.8, 0.82, 0.9), Vector3(0.0, 0.41, -2.7), Color.html("#18181B"), 0.8, true)
	_add_block(Vector3(1.2, 1.6, 0.12), Vector3(0.0, 2.2, -4.0), accent_color.darkened(0.3), 0.7, false)
	_add_block(Vector3(0.14, 0.45, 0.14), Vector3(0.0, 1.05, -2.7), Color.html("#FACC15"), 0.3, false, 1.6)


func _build_office(accent_color: Color) -> void:
	_add_block(Vector3(2.1, 0.78, 0.9), Vector3(0.0, 0.39, -2.8), Color.html("#334155"), 0.5, true)
	_add_block(Vector3(0.85, 0.52, 0.08), Vector3(0.0, 1.08, -3.0), accent_color, 0.3, false, 0.7)
	_add_block(Vector3(0.75, 1.45, 0.75), Vector3(3.1, 0.72, -3.0), Color.html("#CBD5E1"), 0.5, true)


func _build_space_station(accent_color: Color) -> void:
	_add_block(Vector3(2.6, 0.92, 0.85), Vector3(0.0, 0.46, -2.9), Color.html("#334155"), 0.4, true)
	_add_block(Vector3(2.2, 0.25, 0.12), Vector3(0.0, 1.05, -2.8), accent_color, 0.2, false, 1.4)
	# Glowing Viewport Window
	_add_block(Vector3(3.2, 1.6, 0.12), Vector3(0.0, 2.35, -4.0), Color.html("#020617"), 0.2, false)
	_add_block(Vector3(2.9, 1.35, 0.14), Vector3(0.0, 2.35, -3.98), Color.html("#0EA5E9"), 0.2, false, 0.5)
