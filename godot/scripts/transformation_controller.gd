extends RefCounted

## Generalized 14-state Character Transformation Engine for VoxelRiot 3.0.
## Preserves original saved MeshInstance3D materials for seamless round-trip restoration.

const MeshUtils = preload("res://scripts/mesh_utils.gd")

var owner_rig: Node3D
var active_state: String = "none"
var intensity: float = 1.0
var custom_color: String = ""

var _saved_mats: Dictionary = {}  # instance_id -> Material
var _body_meshes: Array[MeshInstance3D] = []
var _hair_meshes: Array[MeshInstance3D] = []
var _eye_wear_meshes: Array[MeshInstance3D] = []
var _orbit_nodes: Array[MeshInstance3D] = []
var _aura_holder: Node3D = null

var _mat_shadow: StandardMaterial3D
var _mat_glow: StandardMaterial3D
var _mat_electric: StandardMaterial3D
var _mat_ghost: StandardMaterial3D
var _mat_robot: StandardMaterial3D
var _mat_fire: StandardMaterial3D
var _mat_ice: StandardMaterial3D
var _mat_energy: StandardMaterial3D
var _mat_dirt: StandardMaterial3D
var _mat_invisible: StandardMaterial3D
var _mat_magic: StandardMaterial3D


func setup(rig: Node3D, aura_parent: Node3D) -> void:
	owner_rig = rig
	_aura_holder = Node3D.new()
	_aura_holder.name = "TransformAuraHolder"
	aura_parent.add_child(_aura_holder)
	_init_shared_materials()


func register_body_mesh(mi: MeshInstance3D, group: String = "body") -> void:
	if mi == null:
		return
	_saved_mats[mi.get_instance_id()] = mi.material_override
	match group:
		"hair":
			_hair_meshes.append(mi)
		"eyewear":
			_eye_wear_meshes.append(mi)
		_:
			_body_meshes.append(mi)


func _init_shared_materials() -> void:
	_mat_shadow = StandardMaterial3D.new()
	_mat_shadow.albedo_color = Color(0.012, 0.012, 0.018, 1.0)
	_mat_shadow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	_mat_glow = StandardMaterial3D.new()
	_mat_glow.albedo_color = Color.html("#FEF08A")
	_mat_glow.emission_enabled = true
	_mat_glow.emission = Color.html("#FACC15")
	_mat_glow.emission_energy_multiplier = 2.4
	_mat_glow.roughness = 0.25

	_mat_electric = StandardMaterial3D.new()
	_mat_electric.albedo_color = Color.html("#38BDF8")
	_mat_electric.emission_enabled = true
	_mat_electric.emission = Color.html("#22D3EE")
	_mat_electric.emission_energy_multiplier = 2.1
	_mat_electric.rim_enabled = true
	_mat_electric.rim = 0.9

	_mat_ghost = StandardMaterial3D.new()
	_mat_ghost.albedo_color = Color(0.70, 0.96, 1.0, 0.48)
	_mat_ghost.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat_ghost.emission_enabled = true
	_mat_ghost.emission = Color.html("#67E8F9")
	_mat_ghost.emission_energy_multiplier = 1.25

	_mat_robot = StandardMaterial3D.new()
	_mat_robot.albedo_color = Color.html("#CBD5E1")
	_mat_robot.metallic = 0.88
	_mat_robot.roughness = 0.22
	_mat_robot.rim_enabled = true
	_mat_robot.rim = 0.5

	_mat_fire = StandardMaterial3D.new()
	_mat_fire.albedo_color = Color.html("#FB923C")
	_mat_fire.emission_enabled = true
	_mat_fire.emission = Color.html("#F97316")
	_mat_fire.emission_energy_multiplier = 2.15

	_mat_ice = StandardMaterial3D.new()
	_mat_ice.albedo_color = Color.html("#E0F2FE")
	_mat_ice.roughness = 0.14
	_mat_ice.metallic = 0.18
	_mat_ice.emission_enabled = true
	_mat_ice.emission = Color.html("#7DD3FC")
	_mat_ice.emission_energy_multiplier = 1.35

	_mat_energy = StandardMaterial3D.new()
	_mat_energy.albedo_color = Color.html("#C084FC")
	_mat_energy.emission_enabled = true
	_mat_energy.emission = Color.html("#A855F7")
	_mat_energy.emission_energy_multiplier = 2.0

	_mat_dirt = StandardMaterial3D.new()
	_mat_dirt.albedo_color = Color.html("#78553A")
	_mat_dirt.roughness = 0.95

	_mat_invisible = StandardMaterial3D.new()
	_mat_invisible.albedo_color = Color(0.85, 0.95, 1.0, 0.14)
	_mat_invisible.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat_invisible.rim_enabled = true
	_mat_invisible.rim = 1.0

	_mat_magic = StandardMaterial3D.new()
	_mat_magic.albedo_color = Color.html("#F472B6")
	_mat_magic.emission_enabled = true
	_mat_magic.emission = Color.html("#FBBF24")
	_mat_magic.emission_energy_multiplier = 1.45


func set_transformation(state_name: String, strength: float = 1.0, color_override: String = "") -> void:
	var norm := state_name.strip_edges().to_lower()
	if norm.is_empty():
		norm = "none"
	if norm == active_state and is_equal_approx(strength, intensity) and color_override == custom_color:
		return

	active_state = norm
	intensity = clampf(strength, 0.1, 2.0)
	custom_color = color_override

	_clear_orbit_nodes()
	_restore_saved_materials()

	if active_state == "none":
		return

	match active_state:
		"shadow_silhouette":
			for mi in _body_meshes + _hair_meshes:
				mi.material_override = _mat_shadow
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			for mi in _eye_wear_meshes:
				mi.visible = false
		"glowing_body":
			var gm: StandardMaterial3D = _mat_glow.duplicate()
			if not custom_color.is_empty():
				gm.albedo_color = Color.html(custom_color)
				gm.emission = Color.html(custom_color)
			for mi in _body_meshes:
				mi.material_override = gm
		"electrified":
			_spawn_orbit_shards("#38BDF8", "#FACC15", 8)
		"ghost":
			for mi in _body_meshes + _hair_meshes:
				mi.material_override = _mat_ghost
		"robot":
			for mi in _body_meshes:
				mi.material_override = _mat_robot
			_spawn_orbit_shards("#22D3EE", "#94A3B8", 4)
		"fire_powered":
			for mi in _body_meshes:
				mi.material_override = _mat_fire
			_spawn_orbit_shards("#F97316", "#FACC15", 8)
		"ice_powered":
			for mi in _body_meshes:
				mi.material_override = _mat_ice
			_spawn_orbit_shards("#BAE6FD", "#38BDF8", 6)
		"energy_powered":
			var em: StandardMaterial3D = _mat_energy.duplicate()
			if not custom_color.is_empty():
				em.albedo_color = Color.html(custom_color)
				em.emission = Color.html(custom_color)
			for mi in _body_meshes:
				mi.material_override = em
			_spawn_orbit_shards(custom_color if not custom_color.is_empty() else "#A855F7", "#FDE047", 8)
		"costume_swap":
			var swap_hex := custom_color if not custom_color.is_empty() else "#F43F5E"
			var cm := StandardMaterial3D.new()
			cm.albedo_color = Color.html(swap_hex)
			cm.roughness = 0.55
			for i in range(mini(_body_meshes.size(), 6)):
				_body_meshes[i].material_override = cm
		"dirt_damage":
			for i in range(_body_meshes.size()):
				if i % 2 == 0:
					_body_meshes[i].material_override = _mat_dirt
		"invisible":
			for mi in _body_meshes + _hair_meshes:
				mi.material_override = _mat_invisible
		"magic_sparkle":
			for i in range(mini(_body_meshes.size(), 5)):
				_body_meshes[i].material_override = _mat_magic
			_spawn_orbit_shards("#FACC15", "#E879F9", 8)


func _restore_saved_materials() -> void:
	for mi in _body_meshes + _hair_meshes + _eye_wear_meshes:
		if mi == null:
			continue
		mi.visible = true
		var key := mi.get_instance_id()
		if _saved_mats.has(key):
			mi.material_override = _saved_mats[key]


func _clear_orbit_nodes() -> void:
	for n in _orbit_nodes:
		if is_instance_valid(n):
			n.queue_free()
	_orbit_nodes.clear()


func _spawn_orbit_shards(hex_a: String, hex_b: String, count: int) -> void:
	if _aura_holder == null:
		return
	var ma := StandardMaterial3D.new()
	ma.albedo_color = Color.html(hex_a)
	ma.emission_enabled = true
	ma.emission = Color.html(hex_a)
	ma.emission_energy_multiplier = 2.6
	ma.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	var mb := StandardMaterial3D.new()
	mb.albedo_color = Color.html(hex_b)
	mb.emission_enabled = true
	mb.emission = Color.html(hex_b)
	mb.emission_energy_multiplier = 2.4
	mb.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	for i in range(count):
		var mi := MeshInstance3D.new()
		mi.mesh = MeshUtils.get_beveled_box(Vector3(0.08, 0.20, 0.04) if active_state == "electrified" else Vector3(0.09, 0.09, 0.09), 0.01)
		mi.material_override = ma if i % 2 == 0 else mb
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_aura_holder.add_child(mi)
		_orbit_nodes.append(mi)


func update(t: float) -> Dictionary:
	var scale_mult := Vector3.ONE
	var y_hover := 0.0
	var is_shadow := active_state == "shadow_silhouette"
	var use_glow_eyes := is_shadow or active_state in ["glowing_body", "electrified", "energy_powered", "fire_powered"]

	match active_state:
		"shadow_silhouette":
			scale_mult = Vector3(1.06, 1.03, 1.06)
		"giant":
			scale_mult = Vector3.ONE * 2.15
		"miniature":
			scale_mult = Vector3.ONE * 0.44
		"ghost":
			y_hover = 0.22 + sin(t * 3.1) * 0.12
		"electrified":
			var pulse := 1.0 + sin(t * 28.0) * 0.025
			scale_mult = Vector3(pulse, 1.0, pulse)

	if not _orbit_nodes.is_empty():
		var spd := 4.8 if active_state == "electrified" else 2.8
		for i in range(_orbit_nodes.size()):
			var ang := t * spd + float(i) * (TAU / float(_orbit_nodes.size()))
			var rad := 0.56 + sin(t * 5.0 + float(i)) * 0.09
			_orbit_nodes[i].position = Vector3(cos(ang) * rad, 0.35 + sin(t * 4.2 + float(i)) * 0.38, sin(ang) * rad)
			_orbit_nodes[i].rotation = Vector3(t * 3.5 + float(i), t * 4.5, ang)

	return {
		"scale_mult": scale_mult,
		"y_hover": y_hover,
		"is_shadow": is_shadow,
		"use_glow_eyes": use_glow_eyes,
	}
