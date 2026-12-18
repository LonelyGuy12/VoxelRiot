class_name EnvironmentBuilder
extends Node3D

const MeshUtils = preload("res://scripts/mesh_utils.gd")
const TexLoader = preload("res://scripts/texture_loader.gd")
const Extras = preload("res://scripts/environment_extras.gd")

## VoxelRiot 3.0 Modular Procedural Environment Construction Engine (29+ Locations):
## - Uses Pillow PNG environment textures (wood planks, diamond wallpaper, subway tile,
##   auditorium diamond carpet, exterior clapboard siding, storefront brick, chalkboards)
## - Seeded layouts ensuring cross-episode continuity when revisiting recurring locations
## - Semantic prop & seating anchors + clean collision bounds.

const OUTDOOR_ENVS := [
	"suburban_exterior", "neighborhood_street", "city_intersection",
	"park", "forest", "playground", "school_playground",
	"backyard", "parking_lot", "city_street"
]

var room_bounds: AABB = AABB(Vector3(-4.2, 0.35, -4.0), Vector3(8.4, 3.8, 10.0))
var obstacles: Array[AABB] = []
var spawn_points: Dictionary = {}
var camera_presets: Dictionary = {}
var interaction_anchors: Dictionary = {}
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

	var wall_color := Color.html(wall_hex)
	var floor_color := Color.html(floor_hex)
	var accent_color := Color.html(accent_hex)

	is_outdoor_scene = theme == "outdoor" or env_id in OUTDOOR_ENVS

	if not is_outdoor_scene:
		var floor_tex := "env/wood_planks_warm.png"
		if env_id in ["school_auditorium", "theater_stage"]:
			floor_tex = "env/carpet_auditorium_red.png"
		elif env_id in ["kitchen", "bathroom"]:
			floor_tex = "env/tile_subway_white.png"
		elif env_id in ["school_corridor", "hospital", "police_station", "laboratory", "underground_facility", "supermarket"]:
			floor_tex = ""

		_add_textured_block(Vector3(10.8, 0.22, 11.8), Vector3(0.0, -0.11, 0.6), floor_color, floor_tex, 0.78, false)

		var wall_tex := ""
		if env_id in ["kitchen", "living_room"]:
			wall_tex = "env/wallpaper_diamond_tan.png"
		elif env_id == "classroom":
			wall_tex = "env/wallpaper_classroom_mint.png"

		var back_w := _add_textured_block(Vector3(10.6, 4.6, 0.32), Vector3(0.0, 2.3, -4.35), wall_color, wall_tex, 0.85, true)
		back_w.name = "BackWall"
		_add_textured_block(Vector3(10.6, 4.6, 0.32), Vector3(0.0, 2.3, 6.45), wall_color.darkened(0.04), wall_tex, 0.88, true)
		_add_textured_block(Vector3(0.32, 4.6, 11.6), Vector3(-4.85, 2.3, 1.0), wall_color.darkened(0.05), wall_tex, 0.88, true)
		_add_textured_block(Vector3(0.32, 4.6, 11.6), Vector3(4.85, 2.3, 1.0), wall_color.darkened(0.05), wall_tex, 0.88, true)
		_add_block(Vector3(10.6, 0.25, 11.6), Vector3(0.0, 4.55, 1.0), Color.html("#F8FAFC") if env_id not in ["school_auditorium", "theater_stage", "haunted_house"] else Color.html("#1E293B"), 0.9, false)

		# Ceiling wood beams + warm recessed ceiling lights (like ref_030 & ref_011)
		if env_id not in ["haunted_house", "underground_facility"]:
			for lx in [-2.2, 2.2]:
				_add_beveled(Vector3(0.22, 0.16, 10.6), Vector3(lx, 4.38, 0.8), Color.html("#78350F") if env_id in ["kitchen", "living_room"] else Color.html("#334155"), 0.65, false, 0.0, 0.02)
			for lz in [-2.2, 0.6]:
				_add_beveled(Vector3(0.7, 0.06, 0.7), Vector3(0.0, 4.40, lz), Color.html("#FEFCE8"), 0.2, false, 0.95, 0.04)
	else:
		room_bounds = AABB(Vector3(-4.8, 0.35, -4.6), Vector3(9.6, 4.4, 11.0))
		var ground_tex := "env/asphalt_road.png" if env_id in ["neighborhood_street", "city_intersection", "parking_lot", "city_street"] else "env/grass_stylized.png"
		_add_textured_block(Vector3(38.0, 0.3, 38.0), Vector3(0.0, -0.15, 0.0), floor_color, ground_tex, 0.90, false)
		# Horizon hills & moon/stars/clouds
		_add_block(Vector3(16.0, 4.8, 4.0), Vector3(-7.0, 2.2, -14.0), Color.html("#15803D").darkened(0.2), 0.95, false)
		_add_block(Vector3(18.0, 5.5, 4.0), Vector3(7.0, 2.5, -15.0), Color.html("#166534").darkened(0.2), 0.95, false)

	match env_id:
		"classroom":
			_build_classroom(accent_color, rng)
		"bedroom":
			_build_bedroom(accent_color, rng)
		"kitchen":
			_build_kitchen(accent_color)
		"living_room":
			_build_living_room(accent_color)
		"suburban_exterior":
			_build_suburban_exterior(accent_color, rng)
		"school_auditorium", "theater_stage":
			_build_auditorium_or_stage(env_id, accent_color)
		"school_corridor":
			_build_corridor(accent_color)
		"neighborhood_street", "city_intersection", "city_street":
			_build_street(accent_color, rng)
		_:
			Extras.build_extra(
				self,
				env_id,
				accent_color,
				rng,
				Callable(self, "_add_block"),
				Callable(self, "_add_beveled"),
				Callable(self, "_add_desk_and_chair"),
				obstacles,
				interaction_anchors
			)


func _make_mat(color: Color, roughness: float = 0.70, emission_energy: float = 0.0, rim: float = 0.12, tex_rel: String = "") -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	var tex := TexLoader.load_tex(tex_rel) if not tex_rel.is_empty() else null
	if tex != null:
		mat.albedo_texture = tex
		mat.albedo_color = Color.WHITE
		mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	else:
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


func _add_textured_block(size: Vector3, pos: Vector3, color: Color, tex_rel: String, roughness: float = 0.75, add_obstacle: bool = true) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.position = pos
	mi.material_override = _make_mat(color, roughness, 0.0, 0.05, tex_rel)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	add_child(mi)
	if add_obstacle:
		obstacles.append(AABB(pos - size * 0.5, size))
	return mi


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


func _add_wall_decal(size: Vector2, pos: Vector3, tex_rel: String, rot_deg: Vector3 = Vector3.ZERO) -> void:
	var tex := TexLoader.load_tex(tex_rel)
	if tex == null:
		return
	var mi := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = size
	mi.mesh = q
	mi.position = pos
	mi.rotation_degrees = rot_deg
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = tex
	mat.albedo_color = Color.WHITE
	mat.roughness = 0.65
	mi.material_override = mat
	add_child(mi)


func _add_desk_and_chair(pos: Vector3, wood_color: Color, metal_color: Color) -> void:
	_add_beveled(Vector3(0.96, 0.08, 0.64), pos + Vector3(0.0, 0.72, 0.0), wood_color, 0.55, true, 0.0, 0.018)
	for lx in [-0.40, 0.40]:
		for lz in [-0.24, 0.24]:
			_add_beveled(Vector3(0.06, 0.70, 0.06), pos + Vector3(lx, 0.35, lz), metal_color, 0.42, false, 0.0, 0.01)
	var chair_pos := pos + Vector3(0.0, 0.0, 0.54)
	_add_beveled(Vector3(0.48, 0.065, 0.46), chair_pos + Vector3(0.0, 0.44, 0.0), wood_color.darkened(0.08), 0.62, false, 0.0, 0.015)
	_add_beveled(Vector3(0.48, 0.46, 0.065), chair_pos + Vector3(0.0, 0.69, 0.20), wood_color.darkened(0.08), 0.62, false, 0.0, 0.015)


func _build_classroom(accent_color: Color, rng: RandomNumberGenerator) -> void:
	var wood := Color.html("#B45309")
	var dark_wood := Color.html("#78350F")
	var metal := Color.html("#475569")

	_add_beveled(Vector3(4.3, 1.92, 0.14), Vector3(0.0, 2.1, -4.12), dark_wood, 0.62, false, 0.0, 0.025)
	_add_textured_block(Vector3(4.0, 1.66, 0.16), Vector3(0.0, 2.1, -4.08), accent_color, "env/blackboard_chalk.png", 0.86, false)
	_add_wall_decal(Vector2(0.92, 1.15), Vector3(-3.05, 2.25, -4.15), "env/poster_science.png")
	_add_wall_decal(Vector2(0.92, 1.15), Vector3(3.05, 2.20, -4.15), "env/poster_wifi_warning.png")

	# Clock & Door & Windows
	_add_beveled(Vector3(0.50, 0.50, 0.10), Vector3(3.05, 3.25, -4.12), Color.html("#F8FAFC"), 0.35, false, 0.0, 0.04)
	_add_block(Vector3(0.04, 0.17, 0.12), Vector3(3.05, 3.31, -4.08), Color.html("#0F172A"), 0.4, false)
	_add_beveled(Vector3(0.18, 2.40, 1.18), Vector3(-4.62, 1.20, -2.0), dark_wood, 0.62, false, 0.0, 0.02)
	for wz in [-1.6, 0.7]:
		_add_beveled(Vector3(0.18, 1.50, 1.60), Vector3(4.62, 2.1, wz), Color.html("#FFFFFF"), 0.45, false, 0.0, 0.02)
		_add_block(Vector3(0.20, 1.34, 1.44), Vector3(4.61, 2.1, wz), Color.html("#BAE6FD"), 0.15, false, 0.85)

	_add_beveled(Vector3(1.52, 0.78, 0.74), Vector3(-2.15, 0.39, -2.80), dark_wood, 0.62, true, 0.0, 0.025)
	_add_beveled(Vector3(0.34, 0.09, 0.25), Vector3(-1.90, 0.82, -2.72), Color.html("#EF4444"), 0.55, false, 0.0, 0.015)
	_add_desk_and_chair(Vector3(-2.05, 0.0, 1.38), wood, metal)
	_add_desk_and_chair(Vector3(2.05, 0.0, 1.38), wood, metal)
	_add_beveled(Vector3(0.30, 0.065, 0.22), Vector3(-2.02, 0.79, 1.34), Color.html("#3B82F6"), 0.55, false, 0.0, 0.012)
	_add_beveled(Vector3(0.28, 0.065, 0.22), Vector3(2.02, 0.79, 1.34), Color.html("#22C55E"), 0.55, false, 0.0, 0.012)
	_add_beveled(Vector3(0.95, 1.75, 0.44), Vector3(3.65, 0.88, -3.55), wood, 0.65, true, 0.0, 0.02)
	interaction_anchors["teacher_desk"] = Vector3(-2.15, 0.0, -2.1)
	interaction_anchors["student_desk_l"] = Vector3(-2.05, 0.0, 1.92)
	interaction_anchors["student_desk_r"] = Vector3(2.05, 0.0, 1.92)


func _build_kitchen(accent_color: Color) -> void:
	var teal := Color.html("#0F766E")
	var counter_top := Color.html("#FEFCE8")
	var curtain := Color.html("#E11D48")
	# Subway-tile backsplash strip behind counters
	_add_textured_block(Vector3(9.4, 1.1, 0.08), Vector3(0.0, 1.45, -4.16), Color.WHITE, "env/tile_subway_white.png", 0.35, false)
	# Lower & upper shaker cabinets with brass pulls
	_add_beveled(Vector3(8.6, 0.92, 0.85), Vector3(0.0, 0.46, -3.72), teal, 0.55, true, 0.0, 0.02)
	_add_beveled(Vector3(8.65, 0.08, 0.92), Vector3(0.0, 0.94, -3.72), counter_top, 0.3, false, 0.0, 0.015)
	for ux in [-2.7, 2.7]:
		_add_beveled(Vector3(2.1, 1.1, 0.52), Vector3(ux, 2.85, -3.88), teal, 0.55, false, 0.0, 0.02)
		_add_beveled(Vector3(0.08, 0.08, 0.04), Vector3(ux - 0.12, 2.45, -3.60), Color.html("#FACC15"), 0.25, false, 0.0, 0.01)
		_add_beveled(Vector3(0.08, 0.08, 0.04), Vector3(ux + 0.12, 2.45, -3.60), Color.html("#FACC15"), 0.25, false, 0.0, 0.01)
	# Curtained Kitchen Window + Wall Clock
	_add_block(Vector3(2.1, 1.4, 0.12), Vector3(0.0, 2.45, -4.12), Color.html("#7DD3FC"), 0.2, false, 0.65)
	_add_beveled(Vector3(0.32, 1.6, 0.16), Vector3(-1.12, 2.45, -4.06), curtain, 0.72, false, 0.0, 0.02)
	_add_beveled(Vector3(0.32, 1.6, 0.16), Vector3(1.12, 2.45, -4.06), curtain, 0.72, false, 0.0, 0.02)
	_add_beveled(Vector3(0.55, 0.55, 0.10), Vector3(-3.8, 3.05, -4.10), Color.html("#DC2626"), 0.35, false, 0.0, 0.06)
	# Kitchen Island in center-front + glowing yellow dish / tray prop
	_add_beveled(Vector3(2.2, 0.90, 1.05), Vector3(-0.3, 0.45, -1.2), teal, 0.55, true, 0.0, 0.025)
	_add_beveled(Vector3(2.3, 0.08, 1.15), Vector3(-0.3, 0.92, -1.2), counter_top, 0.28, false, 0.0, 0.015)
	_add_beveled(Vector3(0.55, 0.12, 0.38), Vector3(0.1, 1.02, -1.2), Color.html("#FACC15"), 0.45, false, 0.25, 0.02)
	interaction_anchors["kitchen_island"] = Vector3(-0.3, 0.0, -0.3)


func _build_suburban_exterior(accent_color: Color, rng: RandomNumberGenerator) -> void:
	# Concrete sidewalk & yard path + Porch + House Facade with crisp warm windows!
	_add_textured_block(Vector3(16.0, 0.12, 2.8), Vector3(0.0, 0.04, 3.6), Color.html("#475569"), "env/asphalt_road.png", 0.85, false)
	_add_beveled(Vector3(2.1, 0.06, 4.4), Vector3(0.0, 0.04, 0.4), Color.html("#94A3B8"), 0.78, false, 0.0, 0.02)
	# White picket fences flanking walkway
	for side_x in [-2.6, 2.6]:
		_add_beveled(Vector3(3.2, 0.75, 0.10), Vector3(side_x, 0.38, 1.9), Color.html("#E2E8F0"), 0.68, true, 0.0, 0.015)
	# Two-story clapboard house backdrop
	_add_textured_block(Vector3(7.6, 4.6, 3.6), Vector3(0.0, 2.3, -4.4), Color.html("#D9A05B"), "env/siding_suburban_tan.png", 0.78, true)
	_add_beveled(Vector3(8.2, 1.2, 4.0), Vector3(0.0, 5.1, -4.4), Color.html("#581C3E"), 0.75, false, 0.0, 0.08)
	# Porch Pillars, warm front door & mullioned amber interior windows (without overblown whiteout!)
	_add_beveled(Vector3(0.28, 2.6, 0.28), Vector3(-1.35, 1.3, -2.35), Color.html("#CBD5E1"), 0.55, true, 0.0, 0.02)
	_add_beveled(Vector3(0.28, 2.6, 0.28), Vector3(1.35, 1.3, -2.35), Color.html("#CBD5E1"), 0.55, true, 0.0, 0.02)
	_add_block(Vector3(1.3, 2.2, 0.18), Vector3(0.0, 1.15, -2.62), Color.html("#92400E"), 0.55, false, 0.25)
	for wx in [-2.4, 2.4]:
		for wy in [1.45, 3.45]:
			_add_block(Vector3(1.55, 1.15, 0.14), Vector3(wx, wy, -2.60), Color.html("#EAB308"), 0.25, false, 0.55)
			_add_block(Vector3(1.62, 0.08, 0.16), Vector3(wx, wy, -2.59), Color.html("#78350F"), 0.6, false)
			_add_block(Vector3(0.08, 1.20, 0.16), Vector3(wx, wy, -2.59), Color.html("#78350F"), 0.6, false)
	# Moon disc in night horizon
	_add_beveled(Vector3(0.95, 0.95, 0.12), Vector3(-2.6, 5.8, -11.5), Color.html("#E2E8F0"), 0.2, false, 0.85, 0.25)
	# Side Storefront (brick pizza diner vibe) & Blocky Yard Trees
	_add_textured_block(Vector3(3.6, 4.2, 3.2), Vector3(6.2, 2.1, -4.2), Color.html("#B91C1C"), "env/brick_storefront_red.png", 0.8, false)
	for tx in [-4.5, 4.2]:
		_add_beveled(Vector3(0.45, 2.0, 0.45), Vector3(tx, 1.0, -1.8), Color.html("#78350F"), 0.82, true, 0.0, 0.03)
		_add_beveled(Vector3(2.1, 1.6, 2.1), Vector3(tx, 2.7, -1.8), Color.html("#15803D"), 0.82, false, 0.0, 0.08)


func _build_auditorium_or_stage(env_id: String, accent_color: Color) -> void:
	# Stage set further back so stepped audience flanks neatly with ZERO overlap!
	_add_beveled(Vector3(9.4, 0.42, 1.4), Vector3(0.0, 0.21, -3.55), Color.html("#334155"), 0.65, true, 0.0, 0.025)
	_add_beveled(Vector3(9.8, 4.4, 0.25), Vector3(0.0, 2.2, -4.2), Color.html("#0F172A"), 0.8, false, 0.0, 0.02)
	_add_beveled(Vector3(1.85, 1.85, 0.14), Vector3(0.0, 2.65, -4.02), Color.html("#FACC15"), 0.28, false, 0.85, 0.08)
	var diag_star := _add_beveled(Vector3(1.85, 1.85, 0.14), Vector3(0.0, 2.65, -4.01), Color.html("#FDE047"), 0.25, false, 0.95, 0.08)
	diag_star.rotation_degrees = Vector3(0.0, 0.0, 45.0)
	_add_beveled(Vector3(1.15, 1.15, 0.16), Vector3(0.0, 2.65, -3.99), Color.html("#1E293B"), 0.45, false, 0.0, 0.06)
	_add_beveled(Vector3(1.5, 4.2, 0.36), Vector3(-3.8, 2.1, -3.6), Color.html("#881337"), 0.78, true, 0.0, 0.06)
	_add_beveled(Vector3(1.5, 4.2, 0.36), Vector3(3.8, 2.1, -3.6), Color.html("#881337"), 0.78, true, 0.0, 0.06)
	_add_wall_decal(Vector2(1.05, 1.3), Vector3(-2.4, 2.65, -4.04), "env/poster_comedy_show.png")
	_add_beveled(Vector3(9.0, 0.22, 0.22), Vector3(0.0, 4.1, -2.0), Color.html("#1E293B"), 0.35, false, 0.0, 0.015)
	_add_beveled(Vector3(0.06, 1.35, 0.06), Vector3(0.0, 1.1, -2.95), Color.html("#64748B"), 0.3, false, 0.0, 0.01)
	_add_beveled(Vector3(0.12, 0.12, 0.12), Vector3(0.0, 1.80, -2.90), Color.html("#CBD5E1"), 0.25, false, 0.0, 0.03)
	interaction_anchors["stage_center"] = Vector3(0.0, 0.42, -3.2)


func _build_street(accent_color: Color, rng: RandomNumberGenerator) -> void:
	# Sidewalk, curb, crosswalk stripes, streetlamps & brick storefront
	_add_block(Vector3(16.0, 0.02, 0.18), Vector3(0.0, 0.015, 0.0), Color.html("#FACC15"), 0.7, false)
	_add_beveled(Vector3(16.0, 0.16, 2.2), Vector3(0.0, 0.08, -4.5), Color.html("#94A3B8"), 0.78, false, 0.0, 0.02)
	_add_textured_block(Vector3(5.4, 4.5, 3.2), Vector3(-3.2, 2.25, -6.2), Color.html("#B91C1C"), "env/brick_storefront_red.png", 0.82, false)
	_add_textured_block(Vector3(5.4, 4.2, 3.2), Vector3(3.2, 2.1, -6.2), Color.html("#D9A05B"), "env/siding_suburban_tan.png", 0.8, false)
	for lx in [-3.4, 3.4]:
		_add_beveled(Vector3(0.18, 3.5, 0.18), Vector3(lx, 1.75, -3.5), Color.html("#1E293B"), 0.35, true, 0.0, 0.02)
		_add_beveled(Vector3(0.42, 0.36, 0.42), Vector3(lx, 3.6, -3.5), Color.html("#FEF08A"), 0.18, false, 1.6, 0.04)


func _build_bedroom(accent_color: Color, _rng: RandomNumberGenerator) -> void:
	_add_beveled(Vector3(3.5, 0.04, 2.9), Vector3(0.0, 0.02, 0.2), accent_color.lightened(0.22), 0.88, false, 0.0, 0.015)
	_add_beveled(Vector3(1.70, 0.44, 2.50), Vector3(-2.8, 0.22, -2.3), Color.html("#78350F"), 0.62, true, 0.0, 0.03)
	_add_beveled(Vector3(1.56, 0.22, 2.34), Vector3(-2.8, 0.54, -2.3), Color.html("#F8FAFC"), 0.82, false, 0.0, 0.04)
	_add_beveled(Vector3(1.58, 0.24, 1.58), Vector3(-2.8, 0.56, -1.9), accent_color, 0.82, false, 0.0, 0.04)
	_add_beveled(Vector3(0.98, 0.18, 0.50), Vector3(-2.8, 0.72, -3.15), Color.html("#FFFFFF"), 0.88, false, 0.0, 0.05)
	_add_beveled(Vector3(1.80, 0.78, 0.80), Vector3(2.2, 0.39, -3.2), Color.html("#1E293B"), 0.45, true, 0.0, 0.025)
	_add_block(Vector3(1.06, 0.54, 0.09), Vector3(2.2, 1.18, -3.40), Color.html("#38BDF8"), 0.18, false, 1.1)
	_add_beveled(Vector3(1.15, 2.15, 0.48), Vector3(-0.6, 1.07, -3.8), Color.html("#92400E"), 0.68, true, 0.0, 0.02)
	_add_wall_decal(Vector2(0.84, 1.08), Vector3(0.8, 2.15, -4.16), "env/poster_comedy_show.png")


func _build_corridor(accent_color: Color) -> void:
	for i in range(5):
		var x := -3.1 + float(i) * 1.12
		_add_beveled(Vector3(0.95, 2.32, 0.62), Vector3(x, 1.16, -3.8), accent_color, 0.42, true, 0.0, 0.025)
		_add_beveled(Vector3(0.08, 0.18, 0.66), Vector3(x + 0.32, 1.25, -3.8), Color.html("#CBD5E1"), 0.28, false, 0.0, 0.01)
	_add_wall_decal(Vector2(0.85, 1.05), Vector3(3.1, 2.15, -4.16), "env/poster_wifi_warning.png")


func _build_living_room(accent_color: Color) -> void:
	_add_textured_block(Vector3(3.6, 0.04, 2.5), Vector3(0.0, 0.02, 0.0), Color.html("#9333EA"), "env/carpet_auditorium_red.png", 0.85, false)
	_add_beveled(Vector3(2.65, 0.86, 0.96), Vector3(0.0, 0.43, -2.9), accent_color, 0.75, true, 0.0, 0.06)
	_add_beveled(Vector3(1.32, 0.44, 0.76), Vector3(0.0, 0.22, -0.8), Color.html("#78350F"), 0.60, true, 0.0, 0.03)
	_add_beveled(Vector3(1.65, 0.98, 0.12), Vector3(-2.6, 1.42, -3.8), Color.html("#0F172A"), 0.22, false, 0.0, 0.02)
