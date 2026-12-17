class_name EnvironmentBuilder
extends Node3D

const MeshUtils = preload("res://scripts/mesh_utils.gd")

## VoxelRiot 2.0 Procedural Stylized Blocky Environment Generator:
## - Beveled modular furniture, warm/spooky indoor ceilings & baseboards, outdoor sky/hills
## - Context-aware prop storytelling (chalkboard art, posters, lamps, wet-paint sign, glowing candles)
## - Clean obstacle AABBs + room bounds so cameras never clip furniture or walls.

var room_bounds: AABB = AABB(Vector3(-3.8, 0.35, -3.8), Vector3(7.6, 3.6, 9.6))
var obstacles: Array[AABB] = []
var spawn_points: Dictionary = {}
var camera_presets: Dictionary = {}
var is_outdoor_scene: bool = false


func build(env_id: String, env_cfg: Dictionary, seed_val: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val

	var wall_hex := str(env_cfg.get("wall_color", "#E2E8F0"))
	var floor_hex := str(env_cfg.get("floor_color", "#C29B61"))
	var accent_hex := str(env_cfg.get("accent_color", "#166534"))
	var theme := str(env_cfg.get("theme", "school"))
	spawn_points = env_cfg.get("spawn_points", {})
	camera_presets = env_cfg.get("camera_presets", {})

	var wall_color := Color.html(wall_hex).lerp(Color.WHITE, rng.randf_range(0.0, 0.06))
	var floor_color := Color.html(floor_hex).lerp(Color.BLACK, rng.randf_range(0.0, 0.06))
	var accent_color := Color.html(accent_hex)

	is_outdoor_scene = theme == "outdoor" or env_id in ["park", "playground", "city_street"]

	if not is_outdoor_scene:
		# Planked/checkered subtle floor tiles + enclosed room + molding + recessed ceiling panels
		_add_block(Vector3(10.4, 0.22, 11.4), Vector3(0.0, -0.11, 0.5), floor_color, 0.80, false)
		for row in range(-4, 6):
			var stripe_col := floor_color.lightened(0.05) if row % 2 == 0 else floor_color.darkened(0.05)
			_add_block(Vector3(9.4, 0.015, 0.96), Vector3(0.0, 0.008, float(row) * 1.0), stripe_col, 0.72, false)

		# 4 enclosed walls + ceiling
		_add_block(Vector3(10.2, 4.6, 0.32), Vector3(0.0, 2.3, -4.25), wall_color, 0.88, true)
		_add_block(Vector3(10.2, 4.6, 0.32), Vector3(0.0, 2.3, 6.25), wall_color.darkened(0.04), 0.88, true)
		_add_block(Vector3(0.32, 4.6, 11.2), Vector3(-4.65, 2.3, 1.0), wall_color.darkened(0.06), 0.88, true)
		_add_block(Vector3(0.32, 4.6, 11.2), Vector3(4.65, 2.3, 1.0), wall_color.darkened(0.06), 0.88, true)
		_add_block(Vector3(10.2, 0.25, 11.2), Vector3(0.0, 4.55, 1.0), wall_color.lightened(0.05), 0.92, false)

		# Wainscot / baseboard & ceiling trim
		_add_block(Vector3(9.6, 0.22, 0.36), Vector3(0.0, 0.11, -4.10), accent_color.darkened(0.35), 0.65, false)
		_add_block(Vector3(9.6, 0.12, 0.36), Vector3(0.0, 4.38, -4.10), wall_color.darkened(0.12), 0.7, false)

		# Soft warm ceiling fixture panels
		if env_id != "haunted_house":
			for lx in [-2.0, 2.0]:
				_add_block(Vector3(1.4, 0.08, 2.6), Vector3(lx, 4.38, -0.5), Color.html("#FEFCE8"), 0.25, false, 0.75)
	else:
		# Vast blocky meadow/ground + distant stylized low-poly horizon hills & voxel clouds
		room_bounds = AABB(Vector3(-4.6, 0.35, -4.5), Vector3(9.2, 4.2, 10.8))
		_add_block(Vector3(36.0, 0.3, 36.0), Vector3(0.0, -0.15, 0.0), floor_color, 0.92, false)
		# Checker meadow accent patches
		for gx in range(-4, 5):
			for gz in range(-4, 4):
				if (gx + gz) % 2 == 0:
					_add_block(Vector3(1.9, 0.02, 1.9), Vector3(float(gx) * 2.0, 0.01, float(gz) * 2.0), floor_color.lightened(0.06), 0.92, false)
		# Horizon blocky mountain silhouettes & clouds
		_add_block(Vector3(14.0, 4.5, 4.0), Vector3(-7.0, 2.1, -13.0), Color.html("#15803D").darkened(0.15), 0.95, false)
		_add_block(Vector3(16.0, 5.8, 4.0), Vector3(6.5, 2.8, -14.5), Color.html("#166534").darkened(0.1), 0.95, false)
		_add_block(Vector3(18.0, 3.2, 4.0), Vector3(0.0, 1.5, -12.0), Color.html("#22C55E").darkened(0.22), 0.95, false)
		for cx in [-4.5, 1.5, 6.0]:
			_add_beveled(Vector3(2.8, 0.75, 1.4), Vector3(cx, 6.2 + rng.randf_range(-0.4, 0.6), -11.5), Color.html("#F8FAFC"), 0.85, false)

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
			_build_haunted_house(accent_color, rng)
		"office":
			_build_office(accent_color)
		"space_station":
			_build_space_station(accent_color)
		_:
			_build_classroom(accent_color, rng)


func _make_mat(color: Color, roughness: float = 0.70, emission_energy: float = 0.0, rim: float = 0.12) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = roughness
	if rim > 0.0:
		mat.rim_enabled = true
		mat.rim = rim
		mat.rim_tint = 0.25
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
	mi.material_override = _make_mat(color, roughness, emission, 0.05)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	add_child(mi)
	if add_obstacle:
		obstacles.append(AABB(pos - size * 0.5, size))
	return mi


func _add_beveled(size: Vector3, pos: Vector3, color: Color, roughness: float = 0.65, add_obstacle: bool = false, emission: float = 0.0, bevel: float = 0.025) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = MeshUtils.get_beveled_box(size, bevel)
	mi.position = pos
	mi.material_override = _make_mat(color, roughness, emission, 0.14)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	add_child(mi)
	if add_obstacle:
		obstacles.append(AABB(pos - size * 0.5, size))
	return mi


func _add_desk_and_chair(pos: Vector3, wood_color: Color, metal_color: Color) -> void:
	_add_beveled(Vector3(0.96, 0.08, 0.64), pos + Vector3(0.0, 0.72, 0.0), wood_color, 0.55, true, 0.0, 0.018)
	for lx in [-0.40, 0.40]:
		for lz in [-0.24, 0.24]:
			_add_beveled(Vector3(0.06, 0.70, 0.06), pos + Vector3(lx, 0.35, lz), metal_color, 0.42, false, 0.0, 0.01)
	var chair_pos := pos + Vector3(0.0, 0.0, 0.54)
	_add_beveled(Vector3(0.48, 0.065, 0.46), chair_pos + Vector3(0.0, 0.44, 0.0), wood_color.darkened(0.08), 0.62, false, 0.0, 0.015)
	_add_beveled(Vector3(0.48, 0.46, 0.065), chair_pos + Vector3(0.0, 0.69, 0.20), wood_color.darkened(0.08), 0.62, false, 0.0, 0.015)
	for cx in [-0.18, 0.18]:
		for cz in [-0.18, 0.18]:
			_add_beveled(Vector3(0.05, 0.44, 0.05), chair_pos + Vector3(cx, 0.22, cz), metal_color, 0.42, false, 0.0, 0.008)


func _build_classroom(accent_color: Color, rng: RandomNumberGenerator) -> void:
	var wood := Color.html("#B45309")
	var dark_wood := Color.html("#78350F")
	var metal := Color.html("#475569")

	# Framed Chalkboard with tray, duster, chalk scribbles
	_add_beveled(Vector3(4.3, 1.92, 0.14), Vector3(0.0, 2.1, -4.02), dark_wood, 0.62, false, 0.0, 0.025)
	_add_block(Vector3(4.0, 1.66, 0.16), Vector3(0.0, 2.1, -3.99), accent_color, 0.86, false)
	_add_beveled(Vector3(4.0, 0.10, 0.22), Vector3(0.0, 1.22, -3.92), dark_wood, 0.55, false, 0.0, 0.018)
	_add_block(Vector3(0.18, 0.06, 0.08), Vector3(-1.3, 1.29, -3.87), Color.html("#0EA5E9"), 0.7, false)
	_add_block(Vector3(1.4, 0.045, 0.04), Vector3(-0.7, 2.42, -3.90), Color.html("#F8FAFC"), 0.5, false)
	_add_block(Vector3(2.1, 0.045, 0.04), Vector3(0.3, 2.14, -3.90), Color.html("#FEF08A"), 0.5, false)
	_add_block(Vector3(0.95, 0.045, 0.04), Vector3(-0.9, 1.82, -3.90), Color.html("#93C5FD"), 0.5, false)

	# Educational Colorful Posters flanking chalkboard
	_add_beveled(Vector3(0.95, 1.15, 0.05), Vector3(-3.0, 2.25, -4.05), Color.html("#F59E0B"), 0.65, false, 0.0, 0.012)
	_add_block(Vector3(0.75, 0.45, 0.06), Vector3(-3.0, 2.42, -4.03), Color.html("#FEF3C7"), 0.7, false)
	_add_beveled(Vector3(0.95, 1.15, 0.05), Vector3(3.0, 2.15, -4.05), Color.html("#3B82F6"), 0.65, false, 0.0, 0.012)
	_add_block(Vector3(0.75, 0.50, 0.06), Vector3(3.0, 2.30, -4.03), Color.html("#DBEAFE"), 0.7, false)

	# Classroom Door with brass handle & window slit
	_add_beveled(Vector3(0.18, 2.40, 1.18), Vector3(-4.42, 1.20, -2.0), dark_wood, 0.62, false, 0.0, 0.02)
	_add_beveled(Vector3(0.22, 0.65, 0.34), Vector3(-4.40, 1.75, -2.0), Color.html("#BAE6FD"), 0.25, false, 0.45, 0.01)
	_add_beveled(Vector3(0.22, 0.11, 0.14), Vector3(-4.35, 1.12, -1.55), Color.html("#FACC15"), 0.25, false, 0.0, 0.015)

	# Mullioned Sunny Windows with soft emissive daylight panes
	for wz in [-1.6, 0.7]:
		_add_beveled(Vector3(0.18, 1.50, 1.60), Vector3(4.42, 2.1, wz), Color.html("#FFFFFF"), 0.45, false, 0.0, 0.02)
		_add_block(Vector3(0.20, 1.34, 1.44), Vector3(4.41, 2.1, wz), Color.html("#BAE6FD"), 0.15, false, 0.95)
		_add_block(Vector3(0.22, 0.06, 1.50), Vector3(4.41, 2.1, wz), Color.html("#FFFFFF"), 0.4, false)
		_add_block(Vector3(0.22, 1.40, 0.06), Vector3(4.41, 2.1, wz), Color.html("#FFFFFF"), 0.4, false)

	# Wall Clock above poster
	_add_beveled(Vector3(0.50, 0.50, 0.10), Vector3(3.0, 3.25, -4.02), Color.html("#F8FAFC"), 0.35, false, 0.0, 0.04)
	_add_block(Vector3(0.04, 0.17, 0.12), Vector3(3.0, 3.31, -3.99), Color.html("#0F172A"), 0.4, false)
	_add_block(Vector3(0.14, 0.04, 0.12), Vector3(3.05, 3.25, -3.99), Color.html("#DC2626"), 0.4, false)

	# Teacher Desk front-left with Books, Apple & Globe-cube
	_add_beveled(Vector3(1.52, 0.78, 0.74), Vector3(-2.15, 0.39, -2.80), dark_wood, 0.62, true, 0.0, 0.025)
	_add_beveled(Vector3(0.34, 0.09, 0.25), Vector3(-1.90, 0.82, -2.72), Color.html("#EF4444"), 0.55, false, 0.0, 0.015)
	_add_beveled(Vector3(0.13, 0.13, 0.13), Vector3(-2.45, 0.84, -2.65), Color.html("#DC2626"), 0.35, false, 0.0, 0.03)
	_add_beveled(Vector3(0.14, 0.16, 0.14), Vector3(-1.60, 0.85, -2.88), Color.html("#FACC15"), 0.4, false, 0.0, 0.02)

	# Student Desks, Stacked Notebooks, Pencil Cups, & Backpacks
	_add_desk_and_chair(Vector3(-2.05, 0.0, 1.38), wood, metal)
	_add_desk_and_chair(Vector3(2.05, 0.0, 1.38), wood, metal)
	var book_colors := ["#3B82F6", "#22C55E", "#A855F7"]
	_add_beveled(Vector3(0.30, 0.065, 0.22), Vector3(-2.02, 0.79, 1.34), Color.html(book_colors[rng.randi() % 3]), 0.55, false, 0.0, 0.012)
	_add_beveled(Vector3(0.28, 0.065, 0.22), Vector3(2.02, 0.79, 1.34), Color.html(book_colors[(rng.randi() + 1) % 3]), 0.55, false, 0.0, 0.012)
	_add_beveled(Vector3(0.26, 0.06, 0.20), Vector3(2.04, 0.85, 1.34), Color.html("#F97316"), 0.55, false, 0.0, 0.012)

	# Classroom Bookshelf & Recycling Bin
	_add_beveled(Vector3(0.95, 1.75, 0.44), Vector3(3.65, 0.88, -3.55), wood, 0.65, true, 0.0, 0.02)
	_add_beveled(Vector3(0.40, 0.54, 0.40), Vector3(-3.75, 0.27, -3.45), metal, 0.48, true, 0.0, 0.025)


func _build_bedroom(accent_color: Color, _rng: RandomNumberGenerator) -> void:
	_add_beveled(Vector3(3.5, 0.04, 2.9), Vector3(0.0, 0.02, 0.2), accent_color.lightened(0.22), 0.88, false, 0.0, 0.015)
	_add_beveled(Vector3(1.70, 0.44, 2.50), Vector3(-2.8, 0.22, -2.3), Color.html("#78350F"), 0.62, true, 0.0, 0.03)
	_add_beveled(Vector3(1.56, 0.22, 2.34), Vector3(-2.8, 0.54, -2.3), Color.html("#F8FAFC"), 0.82, false, 0.0, 0.04)
	_add_beveled(Vector3(1.58, 0.24, 1.58), Vector3(-2.8, 0.56, -1.9), accent_color, 0.82, false, 0.0, 0.04)
	_add_beveled(Vector3(0.98, 0.18, 0.50), Vector3(-2.8, 0.72, -3.15), Color.html("#FFFFFF"), 0.88, false, 0.0, 0.05)

	# Gaming Setup with RGB Rim Monitor, Keyboard & Glowing Lamp
	_add_beveled(Vector3(1.80, 0.78, 0.80), Vector3(2.2, 0.39, -3.2), Color.html("#1E293B"), 0.45, true, 0.0, 0.025)
	_add_beveled(Vector3(1.18, 0.64, 0.08), Vector3(2.2, 1.18, -3.42), Color.html("#0F172A"), 0.25, false, 0.0, 0.015)
	_add_block(Vector3(1.06, 0.54, 0.09), Vector3(2.2, 1.18, -3.40), Color.html("#38BDF8"), 0.18, false, 1.1)
	_add_beveled(Vector3(0.55, 0.04, 0.20), Vector3(2.2, 0.80, -3.05), Color.html("#A855F7"), 0.35, false, 0.55, 0.01)

	# Bookshelf & Posters
	_add_beveled(Vector3(1.15, 2.15, 0.48), Vector3(-0.6, 1.07, -3.8), Color.html("#92400E"), 0.68, true, 0.0, 0.02)
	_add_beveled(Vector3(0.84, 1.15, 0.04), Vector3(0.8, 2.15, -4.02), Color.html("#EC4899"), 0.55, false, 0.0, 0.01)
	_add_beveled(Vector3(0.18, 2.35, 1.12), Vector3(4.42, 1.18, -1.6), Color.html("#78350F"), 0.65, false, 0.0, 0.02)


func _build_corridor(accent_color: Color) -> void:
	for i in range(4):
		var x := -2.7 + float(i) * 1.15
		_add_beveled(Vector3(0.95, 2.32, 0.62), Vector3(x, 1.16, -3.7), accent_color, 0.42, true, 0.0, 0.025)
		_add_beveled(Vector3(0.08, 0.18, 0.66), Vector3(x + 0.32, 1.25, -3.7), Color.html("#CBD5E1"), 0.28, false, 0.0, 0.01)
	_add_beveled(Vector3(1.85, 1.05, 0.08), Vector3(2.5, 1.90, -4.0), Color.html("#F59E0B"), 0.65, false, 0.0, 0.015)


func _build_living_room(accent_color: Color) -> void:
	_add_beveled(Vector3(3.3, 0.04, 2.3), Vector3(0.0, 0.02, 0.0), Color.html("#FDE68A"), 0.88, false, 0.0, 0.015)
	_add_beveled(Vector3(2.65, 0.86, 0.96), Vector3(0.0, 0.43, -2.9), accent_color, 0.75, true, 0.0, 0.06)
	_add_beveled(Vector3(1.32, 0.44, 0.76), Vector3(0.0, 0.22, -0.8), Color.html("#78350F"), 0.60, true, 0.0, 0.03)
	_add_beveled(Vector3(1.65, 0.98, 0.12), Vector3(-2.6, 1.42, -3.8), Color.html("#0F172A"), 0.22, false, 0.0, 0.02)


func _build_supermarket(accent_color: Color) -> void:
	for side in [-2.75, 2.75]:
		_add_beveled(Vector3(1.02, 2.25, 4.45), Vector3(side, 1.12, -1.2), Color.html("#E2E8F0"), 0.55, true, 0.0, 0.02)
		for row in range(3):
			_add_beveled(Vector3(1.08, 0.28, 3.85), Vector3(side, 0.6 + float(row) * 0.62, -1.2), accent_color if row % 2 == 0 else Color.html("#22C55E"), 0.48, false, 0.0, 0.015)
	_add_beveled(Vector3(2.25, 0.96, 0.92), Vector3(0.0, 0.48, -3.0), Color.html("#334155"), 0.45, true, 0.0, 0.025)


func _build_restaurant(accent_color: Color) -> void:
	_add_beveled(Vector3(3.6, 1.05, 0.9), Vector3(0.0, 0.52, -3.2), Color.html("#78350F"), 0.60, true, 0.0, 0.03)
	_add_beveled(Vector3(2.6, 1.1, 0.08), Vector3(0.0, 2.3, -4.02), accent_color, 0.55, false, 0.0, 0.015)
	_add_desk_and_chair(Vector3(-1.6, 0.0, 0.4), Color.html("#F8FAFC"), Color.html("#78350F"))
	_add_desk_and_chair(Vector3(1.6, 0.0, 0.4), Color.html("#F8FAFC"), Color.html("#78350F"))


func _build_hospital(accent_color: Color) -> void:
	_add_beveled(Vector3(1.42, 0.66, 2.22), Vector3(-2.3, 0.33, -2.5), Color.html("#E0F2FE"), 0.45, true, 0.0, 0.04)
	_add_beveled(Vector3(0.82, 1.52, 0.72), Vector3(2.2, 0.76, -2.8), Color.html("#CBD5E1"), 0.38, true, 0.0, 0.025)
	_add_beveled(Vector3(0.7, 0.22, 0.06), Vector3(0.0, 2.3, -4.02), accent_color, 0.45, false, 0.0, 0.01)
	_add_beveled(Vector3(0.22, 0.7, 0.06), Vector3(0.0, 2.3, -4.02), accent_color, 0.45, false, 0.0, 0.01)


func _build_prison_or_police(accent_color: Color, is_prison: bool) -> void:
	for x in range(-3, 4):
		_add_beveled(Vector3(0.08, 3.2, 0.08), Vector3(float(x) * 0.65, 1.6, -3.6), Color.html("#334155"), 0.38, false, 0.0, 0.015)
	if is_prison:
		_add_beveled(Vector3(1.5, 0.45, 2.1), Vector3(-2.5, 0.25, -2.2), Color.html("#475569"), 0.58, true, 0.0, 0.025)
		_add_beveled(Vector3(1.5, 0.2, 2.1), Vector3(-2.5, 1.55, -2.2), Color.html("#475569"), 0.58, false, 0.0, 0.02)
	else:
		_add_beveled(Vector3(2.1, 0.82, 0.9), Vector3(0.0, 0.41, -2.7), Color.html("#334155"), 0.55, true, 0.0, 0.025)
		_add_beveled(Vector3(0.8, 0.8, 0.1), Vector3(2.5, 2.1, -4.0), accent_color, 0.45, false, 0.0, 0.02)


func _build_outdoor_scene(env_id: String, accent_color: Color, rng: RandomNumberGenerator) -> void:
	# Cobblestone / paved center footpath
	for pz in range(-4, 5):
		_add_beveled(Vector3(2.2, 0.04, 0.85), Vector3(0.0, 0.02, float(pz) * 0.98), Color.html("#CBD5E1").lerp(Color.html("#94A3B8"), rng.randf_range(0.0, 0.35)), 0.78, false, 0.0, 0.012)

	# Stylized layered blocky trees or streetlamps
	for x in [-3.4, 3.4]:
		if env_id == "city_street":
			_add_beveled(Vector3(0.18, 3.4, 0.18), Vector3(x, 1.7, -2.8), Color.html("#1E293B"), 0.38, true, 0.0, 0.02)
			_add_beveled(Vector3(0.44, 0.24, 0.44), Vector3(x, 3.45, -2.8), Color.html("#FEF08A"), 0.18, false, 1.6, 0.03)
		else:
			# Layered tree trunk + twin foliage cubes + shade
			_add_beveled(Vector3(0.42, 1.9, 0.42), Vector3(x, 0.95, -2.8), Color.html("#78350F"), 0.80, true, 0.0, 0.03)
			_add_beveled(Vector3(1.85, 1.25, 1.85), Vector3(x, 2.25, -2.8), accent_color, 0.82, false, 0.0, 0.08)
			_add_beveled(Vector3(1.25, 0.95, 1.25), Vector3(x, 3.15, -2.8), accent_color.lightened(0.15), 0.82, false, 0.0, 0.08)
			# Park streetlamp beside path
			_add_beveled(Vector3(0.14, 2.8, 0.14), Vector3(x * 0.65, 1.4, 0.8), Color.html("#1E293B"), 0.4, true, 0.0, 0.02)
			_add_beveled(Vector3(0.32, 0.34, 0.32), Vector3(x * 0.65, 2.95, 0.8), Color.html("#FEF08A"), 0.2, false, 1.3, 0.04)

	# Stylized Stone Fountain center-back (visual depth centerpiece)
	_add_beveled(Vector3(1.9, 0.36, 1.9), Vector3(0.0, 0.18, -3.5), Color.html("#94A3B8"), 0.65, true, 0.0, 0.04)
	_add_beveled(Vector3(1.5, 0.26, 1.5), Vector3(0.0, 0.32, -3.5), Color.html("#38BDF8"), 0.15, false, 0.45, 0.03)
	_add_beveled(Vector3(0.42, 0.95, 0.42), Vector3(0.0, 0.72, -3.5), Color.html("#64748B"), 0.6, false, 0.0, 0.03)

	# Detailed Park Bench with armrests + bright Yellow Caution/Paint Sign beside it!
	_add_beveled(Vector3(1.95, 0.10, 0.62), Vector3(0.0, 0.46, -1.75), Color.html("#B45309"), 0.65, true, 0.0, 0.02)
	_add_beveled(Vector3(1.95, 0.52, 0.10), Vector3(0.0, 0.78, -2.02), Color.html("#92400E"), 0.68, false, 0.0, 0.02)
	for bx in [-0.82, 0.82]:
		_add_beveled(Vector3(0.10, 0.48, 0.56), Vector3(bx, 0.24, -1.75), Color.html("#1E293B"), 0.45, false, 0.0, 0.015)
	_add_beveled(Vector3(0.42, 0.52, 0.08), Vector3(1.22, 0.26, -1.55), Color.html("#FACC15"), 0.45, false, 0.0, 0.015)
	# Colorful flower tufts
	for fx in [-2.6, 2.5, -1.9]:
		_add_beveled(Vector3(0.24, 0.18, 0.24), Vector3(fx, 0.09, -0.4), Color.html("#F472B6"), 0.6, false, 0.0, 0.03)


func _build_haunted_house(accent_color: Color, rng: RandomNumberGenerator) -> void:
	# Ornate dusty rug + Creaky Wooden Center Table + Flickering Candles (with real OmniLight3D glow)
	_add_beveled(Vector3(3.4, 0.035, 2.7), Vector3(0.0, 0.018, -0.2), Color.html("#4C1D95"), 0.9, false, 0.0, 0.012)
	_add_beveled(Vector3(1.85, 0.84, 0.92), Vector3(0.0, 0.42, -2.75), Color.html("#18181B"), 0.75, true, 0.0, 0.03)

	for cx in [-0.55, 0.55]:
		_add_beveled(Vector3(0.12, 0.38, 0.12), Vector3(cx, 1.03, -2.70), Color.html("#E2E8F0"), 0.5, false, 0.0, 0.018)
		_add_beveled(Vector3(0.09, 0.14, 0.09), Vector3(cx, 1.28, -2.70), Color.html("#F59E0B"), 0.2, false, 2.4, 0.015)

	var candle_light := OmniLight3D.new()
	candle_light.light_color = Color.html("#FBBF24")
	candle_light.light_energy = 1.65
	candle_light.omni_range = 6.5
	candle_light.position = Vector3(0.0, 1.65, -2.6)
	add_child(candle_light)

	# Spooky Grand Portrait on back wall with glowing pupil spots + Cobweb Corner Beams
	_add_beveled(Vector3(1.42, 1.85, 0.12), Vector3(0.0, 2.25, -4.02), Color.html("#451A03"), 0.65, false, 0.0, 0.025)
	_add_block(Vector3(1.12, 1.52, 0.14), Vector3(0.0, 2.25, -3.99), accent_color.darkened(0.45), 0.75, false)
	_add_block(Vector3(0.10, 0.08, 0.16), Vector3(-0.18, 2.42, -3.97), Color.html("#A855F7"), 0.2, false, 2.0)
	_add_block(Vector3(0.10, 0.08, 0.16), Vector3(0.18, 2.42, -3.97), Color.html("#A855F7"), 0.2, false, 2.0)

	# Crooked Bookshelves, Old Crates, & Wall Lanterns
	_add_beveled(Vector3(1.15, 2.20, 0.48), Vector3(-3.1, 1.10, -3.6), Color.html("#27272A"), 0.8, true, 0.0, 0.02)
	_add_beveled(Vector3(0.85, 0.75, 0.85), Vector3(3.15, 0.38, -3.25), Color.html("#78350F"), 0.85, true, 0.0, 0.025)
	_add_beveled(Vector3(0.65, 0.58, 0.65), Vector3(3.25, 1.04, -3.30), Color.html("#92400E"), 0.85, false, 0.0, 0.025)
	_add_beveled(Vector3(0.18, 2.45, 1.15), Vector3(-4.42, 1.22, -2.0), Color.html("#27272A"), 0.75, false, 0.0, 0.02)

	# Eerie purple rim crystal sconce
	var eerie := OmniLight3D.new()
	eerie.light_color = Color.html("#A855F7")
	eerie.light_energy = 1.15 + rng.randf_range(-0.1, 0.2)
	eerie.omni_range = 7.0
	eerie.position = Vector3(-2.8, 2.6, -2.0)
	add_child(eerie)


func _build_office(accent_color: Color) -> void:
	_add_beveled(Vector3(2.1, 0.78, 0.9), Vector3(0.0, 0.39, -2.8), Color.html("#334155"), 0.48, true, 0.0, 0.025)
	_add_beveled(Vector3(0.85, 0.52, 0.08), Vector3(0.0, 1.08, -3.0), accent_color, 0.28, false, 0.75, 0.015)
	_add_beveled(Vector3(0.75, 1.45, 0.75), Vector3(3.1, 0.72, -3.0), Color.html("#CBD5E1"), 0.45, true, 0.0, 0.025)


func _build_space_station(accent_color: Color) -> void:
	_add_beveled(Vector3(2.6, 0.92, 0.85), Vector3(0.0, 0.46, -2.9), Color.html("#334155"), 0.38, true, 0.0, 0.03)
	_add_beveled(Vector3(2.2, 0.25, 0.12), Vector3(0.0, 1.05, -2.8), accent_color, 0.2, false, 1.4, 0.015)
	_add_beveled(Vector3(3.2, 1.6, 0.12), Vector3(0.0, 2.35, -4.0), Color.html("#020617"), 0.2, false, 0.0, 0.02)
	_add_block(Vector3(2.9, 1.35, 0.14), Vector3(0.0, 2.35, -3.98), Color.html("#0EA5E9"), 0.18, false, 0.65)
