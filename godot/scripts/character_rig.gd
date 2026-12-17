class_name BlockCharacter
extends Node3D

const MeshUtils = preload("res://scripts/mesh_utils.gd")

## Stylized procedural beveled blocky cartoon rig (VoxelRiot 2.0):
## - Watertight chamfered MeshDataTool geometry cache
## - 11-bone Skeleton3D (hips, torso, head, upper/lower arms, thighs/calves)
## - Squash & stretch, anticipation, follow-through, breathing, foot-grounded stride
## - Viseme/phoneme mouth rig, eye glints, gaze tracking, blinking, tears & blush
## - Layered body + speaking gestures + listener reaction support across 50+ animations

static var _bevel_mesh_cache: Dictionary = {}

var character_id: String = "benny"
var display_name: String = "Benny"
var appearance: Dictionary = {}
var seed_offset: int = 0

var skeleton: Skeleton3D
var anim_player: AnimationPlayer
var hips_idx: int = 0
var torso_idx: int = 1
var head_idx: int = 2
var arm_l_idx: int = 3
var forearm_l_idx: int = 4
var arm_r_idx: int = 5
var forearm_r_idx: int = 6
var leg_l_idx: int = 7
var calf_l_idx: int = 8
var leg_r_idx: int = 9
var calf_r_idx: int = 10

var root_visual: Node3D
var head_mount: Node3D
var face_rig: Node3D
var eye_l_pupil: Node3D
var eye_r_pupil: Node3D
var lid_l: MeshInstance3D
var lid_r: MeshInstance3D
var brow_l: MeshInstance3D
var brow_r: MeshInstance3D
var mouth_group: Node3D
var mouth_cavity: MeshInstance3D
var mouth_teeth: MeshInstance3D
var mouth_tongue: MeshInstance3D
var lip_top: MeshInstance3D
var lip_bottom: MeshInstance3D
var tear_l: MeshInstance3D
var tear_r: MeshInstance3D
var blush_l: MeshInstance3D
var blush_r: MeshInstance3D
var hand_prop_anchor: Node3D
var glitch_cubes: Array[MeshInstance3D] = []

var current_anim: String = "idle"
var _prev_anim_track: String = "idle"
var _anim_start_t: float = 0.0
var current_expr: String = "neutral"
var current_lip_amp: float = 0.0
var current_viseme: String = "rest"
var is_speaking: bool = false
var current_pos: Vector3 = Vector3.ZERO
var current_yaw: float = 0.0
var base_scale: Vector3 = Vector3.ONE

# Smooth bone pose state for overlap & follow-through
var pose_state: Dictionary = {
	"hips_y": 0.0,
	"hips_pitch": 0.0,
	"hips_roll": 0.0,
	"torso_pitch": 0.0,
	"torso_yaw": 0.0,
	"torso_roll": 0.0,
	"head_pitch": 0.0,
	"head_yaw": 0.0,
	"head_roll": 0.0,
	"arm_l": Vector3.ZERO,
	"forearm_l": Vector3.ZERO,
	"arm_r": Vector3.ZERO,
	"forearm_r": Vector3.ZERO,
	"leg_l": Vector3.ZERO,
	"calf_l": Vector3.ZERO,
	"leg_r": Vector3.ZERO,
	"calf_r": Vector3.ZERO,
	"squash_y": 1.0,
}

# Ragdoll state
var ragdoll_active: bool = false
var ragdoll_vel: Vector3 = Vector3.ZERO
var ragdoll_ang: Vector3 = Vector3.ZERO
var ragdoll_rot: Vector3 = Vector3.ZERO
var _last_prop_anim: String = ""


func setup(char_cfg: Dictionary, spawn_pos: Vector3, yaw_deg: float, char_seed: int = 0) -> void:
	character_id = str(char_cfg.get("id", "benny"))
	display_name = str(char_cfg.get("display_name", "Benny"))
	appearance = char_cfg.get("appearance", {})
	seed_offset = char_seed
	current_pos = spawn_pos
	current_yaw = deg_to_rad(yaw_deg)
	position = current_pos
	rotation.y = current_yaw

	var scale_arr: Array = appearance.get("scale", [1.0, 1.0, 1.0])
	if scale_arr.size() == 3:
		base_scale = Vector3(float(scale_arr[0]), float(scale_arr[1]), float(scale_arr[2]))
		scale = base_scale

	_build_skeleton_and_meshes()
	_build_animation_player()


func _make_mat(
	hex_color: String,
	roughness: float = 0.58,
	metallic: float = 0.04,
	emission: Color = Color.BLACK,
	emission_energy: float = 0.0,
	rim: float = 0.18
) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color.html(hex_color)
	mat.roughness = roughness
	mat.metallic = metallic
	if rim > 0.0:
		mat.rim_enabled = true
		mat.rim = rim
		mat.rim_tint = 0.35
	if emission_energy > 0.0:
		mat.emission_enabled = true
		mat.emission = emission
		mat.emission_energy_multiplier = emission_energy
	return mat


static func _get_beveled_box_mesh(box_size: Vector3, bevel: float = 0.025) -> ArrayMesh:
	var safe_bevel := clampf(bevel, 0.002, minf(box_size.x, minf(box_size.y, box_size.z)) * 0.36)
	var key := "%s:%.3f" % [str(box_size.snapped(Vector3(0.005, 0.005, 0.005))), safe_bevel]
	if _bevel_mesh_cache.has(key):
		return _bevel_mesh_cache[key]

	var box := BoxMesh.new()
	box.size = box_size
	box.subdivide_width = 2
	box.subdivide_height = 2
	box.subdivide_depth = 2

	var arr_mesh := ArrayMesh.new()
	arr_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, box.get_mesh_arrays())

	var mdt := MeshDataTool.new()
	mdt.create_from_surface(arr_mesh, 0)
	var inner := Vector3(
		maxf(0.002, box_size.x * 0.5 - safe_bevel),
		maxf(0.002, box_size.y * 0.5 - safe_bevel),
		maxf(0.002, box_size.z * 0.5 - safe_bevel)
	)
	for i in range(mdt.get_vertex_count()):
		var p := mdt.get_vertex(i)
		var c := Vector3(
			clampf(p.x, -inner.x, inner.x),
			clampf(p.y, -inner.y, inner.y),
			clampf(p.z, -inner.z, inner.z)
		)
		var diff := p - c
		if diff.length_squared() > 1e-8:
			var n := diff.normalized()
			mdt.set_vertex(i, c + n * safe_bevel)
			mdt.set_vertex_normal(i, n)

	var out_mesh := ArrayMesh.new()
	mdt.commit_to_surface(out_mesh)
	_bevel_mesh_cache[key] = out_mesh
	return out_mesh


func _add_beveled(
	parent: Node3D,
	box_size: Vector3,
	pos: Vector3,
	mat: Material,
	rot_deg: Vector3 = Vector3.ZERO,
	bevel: float = 0.025
) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = MeshUtils.get_beveled_box(box_size, bevel)
	mi.material_override = mat
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	parent.add_child(mi)
	return mi


func _add_box(parent: Node3D, box_size: Vector3, pos: Vector3, mat: Material, rot_deg: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	mesh.size = box_size
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	parent.add_child(mi)
	return mi


func _attach_bone(bone_name: String) -> BoneAttachment3D:
	var att := BoneAttachment3D.new()
	att.name = "Attach_" + bone_name
	att.bone_name = bone_name
	skeleton.add_child(att)
	return att


func _build_skeleton_and_meshes() -> void:
	root_visual = Node3D.new()
	root_visual.name = "VisualRoot"
	add_child(root_visual)

	skeleton = Skeleton3D.new()
	skeleton.name = "BlockSkeleton"
	root_visual.add_child(skeleton)

	# 11-bone articulated hierarchy (face points toward -Z locally)
	hips_idx = skeleton.add_bone("hips")
	skeleton.set_bone_rest(hips_idx, Transform3D(Basis(), Vector3(0.0, 0.74, 0.0)))

	torso_idx = skeleton.add_bone("torso")
	skeleton.set_bone_parent(torso_idx, hips_idx)
	skeleton.set_bone_rest(torso_idx, Transform3D(Basis(), Vector3(0.0, 0.02, 0.0)))

	head_idx = skeleton.add_bone("head")
	skeleton.set_bone_parent(head_idx, torso_idx)
	skeleton.set_bone_rest(head_idx, Transform3D(Basis(), Vector3(0.0, 0.71, 0.0)))

	arm_l_idx = skeleton.add_bone("arm_l")
	skeleton.set_bone_parent(arm_l_idx, torso_idx)
	skeleton.set_bone_rest(arm_l_idx, Transform3D(Basis(), Vector3(-0.41, 0.59, 0.0)))

	forearm_l_idx = skeleton.add_bone("forearm_l")
	skeleton.set_bone_parent(forearm_l_idx, arm_l_idx)
	skeleton.set_bone_rest(forearm_l_idx, Transform3D(Basis(), Vector3(0.0, -0.32, 0.0)))

	arm_r_idx = skeleton.add_bone("arm_r")
	skeleton.set_bone_parent(arm_r_idx, torso_idx)
	skeleton.set_bone_rest(arm_r_idx, Transform3D(Basis(), Vector3(0.41, 0.59, 0.0)))

	forearm_r_idx = skeleton.add_bone("forearm_r")
	skeleton.set_bone_parent(forearm_r_idx, arm_r_idx)
	skeleton.set_bone_rest(forearm_r_idx, Transform3D(Basis(), Vector3(0.0, -0.32, 0.0)))

	leg_l_idx = skeleton.add_bone("leg_l")
	skeleton.set_bone_parent(leg_l_idx, hips_idx)
	skeleton.set_bone_rest(leg_l_idx, Transform3D(Basis(), Vector3(-0.17, 0.0, 0.0)))

	calf_l_idx = skeleton.add_bone("calf_l")
	skeleton.set_bone_parent(calf_l_idx, leg_l_idx)
	skeleton.set_bone_rest(calf_l_idx, Transform3D(Basis(), Vector3(0.0, -0.32, 0.0)))

	leg_r_idx = skeleton.add_bone("leg_r")
	skeleton.set_bone_parent(leg_r_idx, hips_idx)
	skeleton.set_bone_rest(leg_r_idx, Transform3D(Basis(), Vector3(0.17, 0.0, 0.0)))

	calf_r_idx = skeleton.add_bone("calf_r")
	skeleton.set_bone_parent(calf_r_idx, leg_r_idx)
	skeleton.set_bone_rest(calf_r_idx, Transform3D(Basis(), Vector3(0.0, -0.32, 0.0)))

	skeleton.reset_bone_poses()

	var skin_hex := str(appearance.get("skin_color", "#F3C69F"))
	var torso_hex := str(appearance.get("torso_color", "#2563EB"))
	var leg_hex := str(appearance.get("leg_color", "#1E3A8A"))
	var accent_hex := str(appearance.get("accent_color", "#60A5FA"))
	var hair_hex := str(appearance.get("hair_color", "#5C3A21"))

	var skin_mat := _make_mat(skin_hex, 0.50, 0.02, Color.BLACK, 0.0, 0.22)
	var torso_mat := _make_mat(torso_hex, 0.72, 0.03, Color.BLACK, 0.0, 0.24)
	var torso_dark := _make_mat(Color.html(torso_hex).darkened(0.22).to_html(), 0.74, 0.04)
	var leg_mat := _make_mat(leg_hex, 0.76, 0.02, Color.BLACK, 0.0, 0.16)
	var accent_mat := _make_mat(accent_hex, 0.42, 0.08, Color.BLACK, 0.0, 0.28)
	var hair_mat := _make_mat(hair_hex, 0.66, 0.04)
	var belt_mat := _make_mat("#1E293B", 0.45, 0.18)
	var buckle_mat := _make_mat("#FBBF24", 0.25, 0.65)
	var accessories: Array = appearance.get("accessories", [])

	# Layered Beveled Torso & Clothing
	var torso_att := _attach_bone("torso")
	_add_beveled(torso_att, Vector3(0.62, 0.66, 0.36), Vector3(0.0, 0.34, 0.0), torso_mat, Vector3.ZERO, 0.045)
	# Waistband / Belt + buckle
	_add_beveled(torso_att, Vector3(0.64, 0.08, 0.38), Vector3(0.0, 0.04, 0.0), belt_mat, Vector3.ZERO, 0.018)
	_add_beveled(torso_att, Vector3(0.11, 0.07, 0.03), Vector3(0.0, 0.04, -0.195), buckle_mat, Vector3.ZERO, 0.008)
	# Shirt collar + hem detail
	_add_beveled(torso_att, Vector3(0.36, 0.08, 0.38), Vector3(0.0, 0.65, 0.0), _make_mat("#F8FAFC", 0.52), Vector3.ZERO, 0.02)
	# Hood/lapel accents & pocket
	_add_beveled(torso_att, Vector3(0.16, 0.16, 0.03), Vector3(0.16, 0.44, -0.185), torso_dark, Vector3.ZERO, 0.008)

	if accessories.has("red_tie"):
		_add_beveled(torso_att, Vector3(0.11, 0.10, 0.04), Vector3(0.0, 0.58, -0.195), _make_mat("#B91C1C", 0.45), Vector3.ZERO, 0.012)
		_add_beveled(torso_att, Vector3(0.10, 0.38, 0.035), Vector3(0.0, 0.38, -0.19), _make_mat("#DC2626", 0.42), Vector3.ZERO, 0.012)
	if accessories.has("backpack_strap"):
		_add_beveled(torso_att, Vector3(0.50, 0.52, 0.24), Vector3(0.0, 0.34, 0.28), _make_mat("#B45309", 0.68), Vector3.ZERO, 0.04)
		_add_beveled(torso_att, Vector3(0.38, 0.22, 0.08), Vector3(0.0, 0.24, 0.38), _make_mat("#92400E", 0.7), Vector3.ZERO, 0.025)
		_add_beveled(torso_att, Vector3(0.08, 0.65, 0.40), Vector3(-0.18, 0.35, 0.0), _make_mat("#92400E", 0.7), Vector3.ZERO, 0.015)
		_add_beveled(torso_att, Vector3(0.08, 0.65, 0.40), Vector3(0.18, 0.35, 0.0), _make_mat("#92400E", 0.7), Vector3.ZERO, 0.015)

	# Upper + Forearms + Layered Shoulder Caps & Articulated Hands
	var arm_l_att := _attach_bone("arm_l")
	_add_beveled(arm_l_att, Vector3(0.24, 0.20, 0.24), Vector3(0.01, -0.02, 0.0), torso_mat, Vector3.ZERO, 0.065)
	_add_beveled(arm_l_att, Vector3(0.24, 0.34, 0.25), Vector3(0.0, -0.15, 0.0), torso_mat, Vector3.ZERO, 0.035)
	_add_beveled(arm_l_att, Vector3(0.255, 0.06, 0.265), Vector3(0.0, -0.28, 0.0), accent_mat, Vector3.ZERO, 0.012)
	var forearm_l_att := _attach_bone("forearm_l")
	_add_beveled(forearm_l_att, Vector3(0.21, 0.22, 0.22), Vector3(0.0, -0.11, 0.0), torso_dark, Vector3.ZERO, 0.028)
	_add_beveled(forearm_l_att, Vector3(0.19, 0.17, 0.20), Vector3(0.0, -0.27, -0.01), skin_mat, Vector3.ZERO, 0.032)
	_add_beveled(forearm_l_att, Vector3(0.06, 0.09, 0.06), Vector3(0.08, -0.26, -0.07), skin_mat, Vector3.ZERO, 0.014)

	var arm_r_att := _attach_bone("arm_r")
	_add_beveled(arm_r_att, Vector3(0.24, 0.20, 0.24), Vector3(-0.01, -0.02, 0.0), torso_mat, Vector3.ZERO, 0.065)
	_add_beveled(arm_r_att, Vector3(0.24, 0.34, 0.25), Vector3(0.0, -0.15, 0.0), torso_mat, Vector3.ZERO, 0.035)
	_add_beveled(arm_r_att, Vector3(0.255, 0.06, 0.265), Vector3(0.0, -0.28, 0.0), accent_mat, Vector3.ZERO, 0.012)
	var forearm_r_att := _attach_bone("forearm_r")
	_add_beveled(forearm_r_att, Vector3(0.21, 0.22, 0.22), Vector3(0.0, -0.11, 0.0), torso_dark, Vector3.ZERO, 0.028)
	_add_beveled(forearm_r_att, Vector3(0.19, 0.17, 0.20), Vector3(0.0, -0.27, -0.01), skin_mat, Vector3.ZERO, 0.032)
	_add_beveled(forearm_r_att, Vector3(0.06, 0.09, 0.06), Vector3(-0.08, -0.26, -0.07), skin_mat, Vector3.ZERO, 0.014)

	hand_prop_anchor = Node3D.new()
	hand_prop_anchor.position = Vector3(0.0, -0.32, -0.13)
	forearm_r_att.add_child(hand_prop_anchor)

	# Thighs + Calves + Layered Sneakers (Upper + White Outsole + Toe Cap)
	var shoe_main := _make_mat("#DC2626", 0.38, 0.05) if accessories.has("red_sneakers") else _make_mat("#1E293B", 0.42, 0.08)
	var sole_mat := _make_mat("#F8FAFC", 0.52)

	for side_cfg in [["leg_l", "calf_l"], ["leg_r", "calf_r"]]:
		var thigh_att := _attach_bone(side_cfg[0])
		_add_beveled(thigh_att, Vector3(0.27, 0.34, 0.29), Vector3(0.0, -0.16, 0.0), leg_mat, Vector3.ZERO, 0.035)
		var calf_att := _attach_bone(side_cfg[1])
		_add_beveled(calf_att, Vector3(0.25, 0.28, 0.27), Vector3(0.0, -0.14, 0.0), leg_mat, Vector3.ZERO, 0.032)
		# Sneaker body, toe cap & bright outsole sitting squarely at rest Y=0.0
		_add_beveled(calf_att, Vector3(0.27, 0.11, 0.35), Vector3(0.0, -0.32, -0.035), shoe_main, Vector3.ZERO, 0.025)
		_add_beveled(calf_att, Vector3(0.28, 0.045, 0.365), Vector3(0.0, -0.39, -0.035), sole_mat, Vector3.ZERO, 0.012)
		_add_beveled(calf_att, Vector3(0.23, 0.06, 0.08), Vector3(0.0, -0.335, -0.19), sole_mat, Vector3.ZERO, 0.018)

	# Beveled Head + Neck + Sculpted Ears + Hair + Expressive FaceRig
	head_mount = _attach_bone("head")
	_add_beveled(head_mount, Vector3(0.24, 0.10, 0.24), Vector3(0.0, 0.01, 0.0), skin_mat, Vector3.ZERO, 0.03)
	_add_beveled(head_mount, Vector3(0.58, 0.56, 0.54), Vector3(0.0, 0.29, 0.0), skin_mat, Vector3.ZERO, 0.06)
	# Clean crisp ears (unbeveled to avoid specular rim crease on thin sides)
	_add_box(head_mount, Vector3(0.055, 0.13, 0.085), Vector3(-0.30, 0.29, 0.01), skin_mat)
	_add_box(head_mount, Vector3(0.055, 0.13, 0.085), Vector3(0.30, 0.29, 0.01), skin_mat)

	_build_hair(head_mount, str(appearance.get("hair_style", "messy_tuft")), hair_mat, accent_mat, accessories)
	_build_face_rig(head_mount, skin_mat, accessories)

	if bool(appearance.get("glitch_fx", false)):
		_build_glitch_aura(torso_att, accent_mat)


func _build_hair(parent: Node3D, style: String, hair_mat: Material, accent_mat: Material, accessories: Array) -> void:
	match style:
		"messy_tuft":
			_add_beveled(parent, Vector3(0.62, 0.15, 0.58), Vector3(0.0, 0.56, 0.01), hair_mat, Vector3.ZERO, 0.04)
			_add_beveled(parent, Vector3(0.24, 0.15, 0.24), Vector3(-0.12, 0.65, -0.09), hair_mat, Vector3(12, 0, 15), 0.035)
			_add_beveled(parent, Vector3(0.20, 0.13, 0.22), Vector3(0.15, 0.64, 0.04), hair_mat, Vector3(-10, 0, -18), 0.03)
			_add_beveled(parent, Vector3(0.56, 0.14, 0.10), Vector3(0.0, 0.50, -0.24), hair_mat, Vector3(14, 0, 0), 0.025)
		"spiky_crop":
			_add_beveled(parent, Vector3(0.60, 0.13, 0.56), Vector3(0.0, 0.56, 0.01), hair_mat, Vector3.ZERO, 0.035)
			for i in range(-1, 2):
				_add_beveled(parent, Vector3(0.16, 0.16, 0.18), Vector3(i * 0.16, 0.64, -0.04), hair_mat, Vector3(-14, 0, i * -12), 0.03)
		"sleek_bob":
			_add_beveled(parent, Vector3(0.64, 0.15, 0.60), Vector3(0.0, 0.57, 0.02), hair_mat, Vector3.ZERO, 0.045)
			_add_beveled(parent, Vector3(0.11, 0.45, 0.52), Vector3(-0.32, 0.34, 0.04), hair_mat, Vector3.ZERO, 0.03)
			_add_beveled(parent, Vector3(0.11, 0.45, 0.52), Vector3(0.32, 0.34, 0.04), hair_mat, Vector3.ZERO, 0.03)
			_add_beveled(parent, Vector3(0.64, 0.47, 0.13), Vector3(0.0, 0.33, 0.27), hair_mat, Vector3.ZERO, 0.035)
		"flat_top_gray":
			_add_beveled(parent, Vector3(0.62, 0.14, 0.57), Vector3(0.0, 0.56, 0.02), hair_mat, Vector3.ZERO, 0.03)
			_add_beveled(parent, Vector3(0.10, 0.24, 0.44), Vector3(-0.30, 0.42, 0.08), hair_mat, Vector3.ZERO, 0.025)
			_add_beveled(parent, Vector3(0.10, 0.24, 0.44), Vector3(0.30, 0.42, 0.08), hair_mat, Vector3.ZERO, 0.025)
		"voxel_crown":
			var glow_mat := _make_mat("#22D3EE", 0.22, 0.15, Color.html("#22D3EE"), 1.8)
			_add_beveled(parent, Vector3(0.60, 0.12, 0.56), Vector3(0.0, 0.56, 0.0), hair_mat, Vector3.ZERO, 0.03)
			_add_beveled(parent, Vector3(0.13, 0.18, 0.13), Vector3(-0.18, 0.67, -0.10), glow_mat, Vector3.ZERO, 0.02)
			_add_beveled(parent, Vector3(0.15, 0.22, 0.15), Vector3(0.0, 0.69, 0.0), accent_mat, Vector3.ZERO, 0.025)
			_add_beveled(parent, Vector3(0.13, 0.18, 0.13), Vector3(0.18, 0.67, 0.10), glow_mat, Vector3.ZERO, 0.02)

	if accessories.has("backward_cap"):
		var cap_mat := _make_mat("#15803D", 0.52)
		_add_beveled(parent, Vector3(0.63, 0.16, 0.58), Vector3(0.0, 0.59, 0.02), cap_mat, Vector3.ZERO, 0.04)
		_add_beveled(parent, Vector3(0.44, 0.045, 0.28), Vector3(0.0, 0.55, 0.37), _make_mat("#14532D", 0.52), Vector3.ZERO, 0.015)


func _build_face_rig(parent: Node3D, skin_mat: Material, accessories: Array) -> void:
	face_rig = Node3D.new()
	face_rig.name = "FaceRig"
	face_rig.position = Vector3(0.0, 0.29, -0.268)
	parent.add_child(face_rig)

	var white_mat := _make_mat("#FFFFFF", 0.18, 0.0, Color.WHITE, 0.05)
	var dark_mat := _make_mat("#0F172A", 0.12, 0.05)
	var brow_mat := _make_mat(str(appearance.get("hair_color", "#1E293B")), 0.65)
	var mouth_dark := _make_mat("#450A0A", 0.45)
	var teeth_mat := _make_mat("#F8FAFC", 0.25)
	var tongue_mat := _make_mat("#FB7185", 0.45)
	var lip_mat := _make_mat("#7F1D1D", 0.5)

	# Stylized subtle blocky nose bump
	_add_beveled(face_rig, Vector3(0.065, 0.055, 0.045), Vector3(0.0, -0.025, -0.014), skin_mat, Vector3.ZERO, 0.014)

	# Eyes with glossy white glints for liveliness
	_add_beveled(face_rig, Vector3(0.13, 0.13, 0.025), Vector3(-0.135, 0.05, 0.0), white_mat, Vector3.ZERO, 0.008)
	_add_beveled(face_rig, Vector3(0.13, 0.13, 0.025), Vector3(0.135, 0.05, 0.0), white_mat, Vector3.ZERO, 0.008)

	eye_l_pupil = Node3D.new()
	eye_l_pupil.position = Vector3(-0.135, 0.05, -0.012)
	face_rig.add_child(eye_l_pupil)
	_add_beveled(eye_l_pupil, Vector3(0.065, 0.075, 0.02), Vector3.ZERO, dark_mat, Vector3.ZERO, 0.008)
	_add_box(eye_l_pupil, Vector3(0.022, 0.022, 0.008), Vector3(0.015, 0.018, -0.01), white_mat)

	eye_r_pupil = Node3D.new()
	eye_r_pupil.position = Vector3(0.135, 0.05, -0.012)
	face_rig.add_child(eye_r_pupil)
	_add_beveled(eye_r_pupil, Vector3(0.065, 0.075, 0.02), Vector3.ZERO, dark_mat, Vector3.ZERO, 0.008)
	_add_box(eye_r_pupil, Vector3(0.022, 0.022, 0.008), Vector3(0.015, 0.018, -0.01), white_mat)

	lid_l = _add_beveled(face_rig, Vector3(0.14, 0.14, 0.03), Vector3(-0.135, 0.115, -0.014), skin_mat, Vector3.ZERO, 0.006)
	lid_l.scale.y = 0.05
	lid_r = _add_beveled(face_rig, Vector3(0.14, 0.14, 0.03), Vector3(0.135, 0.115, -0.014), skin_mat, Vector3.ZERO, 0.006)
	lid_r.scale.y = 0.05

	# Expressive Eyebrows
	brow_l = _add_beveled(face_rig, Vector3(0.15, 0.038, 0.032), Vector3(-0.135, 0.155, -0.014), brow_mat, Vector3.ZERO, 0.01)
	brow_r = _add_beveled(face_rig, Vector3(0.15, 0.038, 0.032), Vector3(0.135, 0.155, -0.014), brow_mat, Vector3.ZERO, 0.01)

	# Character accessories on face
	if accessories.has("round_glasses"):
		var frame_mat := _make_mat("#1E1B4B", 0.25, 0.35)
		_add_beveled(face_rig, Vector3(0.17, 0.022, 0.035), Vector3(-0.135, 0.115, -0.018), frame_mat, Vector3.ZERO, 0.006)
		_add_beveled(face_rig, Vector3(0.17, 0.022, 0.035), Vector3(-0.135, -0.015, -0.018), frame_mat, Vector3.ZERO, 0.006)
		_add_beveled(face_rig, Vector3(0.17, 0.022, 0.035), Vector3(0.135, 0.115, -0.018), frame_mat, Vector3.ZERO, 0.006)
		_add_beveled(face_rig, Vector3(0.17, 0.022, 0.035), Vector3(0.135, -0.015, -0.018), frame_mat, Vector3.ZERO, 0.006)
		_add_beveled(face_rig, Vector3(0.09, 0.022, 0.035), Vector3(0.0, 0.055, -0.018), frame_mat, Vector3.ZERO, 0.006)

	if accessories.has("mustache"):
		_add_beveled(face_rig, Vector3(0.26, 0.048, 0.038), Vector3(0.0, -0.065, -0.018), brow_mat, Vector3.ZERO, 0.014)

	if accessories.has("neon_visor"):
		var visor_mat := _make_mat("#06B6D4", 0.08, 0.25, Color.html("#22D3EE"), 1.3)
		visor_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		visor_mat.albedo_color.a = 0.42
		_add_beveled(face_rig, Vector3(0.48, 0.135, 0.035), Vector3(0.0, 0.05, -0.024), visor_mat, Vector3.ZERO, 0.01)

	# Articulated Viseme Mouth Rig
	mouth_group = Node3D.new()
	mouth_group.position = Vector3(0.0, -0.145, -0.006)
	face_rig.add_child(mouth_group)

	mouth_cavity = _add_beveled(mouth_group, Vector3(0.18, 0.095, 0.025), Vector3.ZERO, mouth_dark, Vector3.ZERO, 0.008)
	mouth_teeth = _add_beveled(mouth_group, Vector3(0.145, 0.024, 0.028), Vector3(0.0, 0.03, -0.004), teeth_mat, Vector3.ZERO, 0.006)
	mouth_tongue = _add_beveled(mouth_group, Vector3(0.11, 0.022, 0.026), Vector3(0.0, -0.028, -0.004), tongue_mat, Vector3.ZERO, 0.008)
	lip_top = _add_box(mouth_group, Vector3(0.20, 0.016, 0.03), Vector3(0.0, 0.048, -0.005), lip_mat)
	lip_bottom = _add_box(mouth_group, Vector3(0.18, 0.016, 0.03), Vector3(0.0, -0.048, -0.005), lip_mat)

	# Emotional accents: glossy tears & blush
	var tear_mat := _make_mat("#38BDF8", 0.15, 0.0, Color.html("#38BDF8"), 0.5)
	tear_l = _add_beveled(face_rig, Vector3(0.042, 0.15, 0.022), Vector3(-0.14, -0.06, -0.015), tear_mat, Vector3.ZERO, 0.01)
	tear_r = _add_beveled(face_rig, Vector3(0.042, 0.15, 0.022), Vector3(0.14, -0.06, -0.015), tear_mat, Vector3.ZERO, 0.01)
	tear_l.visible = false
	tear_r.visible = false

	var blush_mat := _make_mat("#FB7185", 0.65)
	blush_l = _add_beveled(face_rig, Vector3(0.095, 0.042, 0.016), Vector3(-0.19, -0.055, -0.008), blush_mat, Vector3.ZERO, 0.01)
	blush_r = _add_beveled(face_rig, Vector3(0.095, 0.042, 0.016), Vector3(0.19, -0.055, -0.008), blush_mat, Vector3.ZERO, 0.01)
	blush_l.visible = false
	blush_r.visible = false


func _build_glitch_aura(parent: Node3D, accent_mat: Material) -> void:
	var neon := _make_mat("#22D3EE", 0.18, 0.2, Color.html("#22D3EE"), 2.2)
	_add_beveled(parent, Vector3(0.18, 0.18, 0.05), Vector3(0.0, 0.36, -0.185), neon, Vector3(0, 0, 45), 0.01)
	for i in range(5):
		var c := _add_beveled(parent, Vector3(0.085, 0.085, 0.085), Vector3(0.0, 0.5, 0.0), neon if i % 2 == 0 else accent_mat, Vector3.ZERO, 0.012)
		glitch_cubes.append(c)


func _build_animation_player() -> void:
	anim_player = AnimationPlayer.new()
	anim_player.name = "CharacterAnimPlayer"
	add_child(anim_player)
	var lib := AnimationLibrary.new()
	var idle_clip := Animation.new()
	idle_clip.length = 2.0
	idle_clip.loop_mode = Animation.LOOP_LINEAR
	lib.add_animation("idle_breathe", idle_clip)
	anim_player.add_animation_library("", lib)


func update_state(
	t: float,
	anim_name: String,
	expr_name: String,
	lip_amp: float,
	speaking: bool,
	target_pos: Vector3,
	look_target: Vector3,
	has_look_target: bool,
	viseme_shape: String = "rest",
	intensity: float = 1.0,
	listener_gesture: String = ""
) -> void:
	if anim_name != _prev_anim_track:
		_prev_anim_track = anim_name
		_anim_start_t = t

	current_anim = anim_name
	current_expr = expr_name
	is_speaking = speaking
	current_lip_amp = clampf(lip_amp if speaking else 0.0, 0.0, 1.0)
	current_viseme = viseme_shape if speaking else "rest"

	# Update world position cleanly (preventing foot sliding during idle / non-locomotion beats)
	if anim_name in ["walk", "run", "sprint", "chase", "sneak", "crawl", "teleport"]:
		var move_speed := 0.20 if anim_name in ["walk", "sneak"] else 0.44
		if anim_name == "teleport":
			current_pos = target_pos
		else:
			current_pos = current_pos.lerp(target_pos, move_speed)
	elif anim_name != "ragdoll":
		current_pos = current_pos.lerp(target_pos, 0.18)

	# Smoothly orient toward look_target
	if has_look_target and anim_name != "ragdoll":
		var dir := look_target - current_pos
		dir.y = 0.0
		if dir.length() > 0.05:
			var desired_yaw := atan2(-dir.x, -dir.z)
			current_yaw = lerp_angle(current_yaw, desired_yaw, 0.20)

	# Controlled cartoon ragdoll physics
	if anim_name == "ragdoll":
		if not ragdoll_active:
			ragdoll_active = true
			ragdoll_vel = Vector3(sin(float(seed_offset) + t) * 2.1, 4.3, 1.7)
			ragdoll_ang = Vector3(7.2, 4.1, 5.8)
			ragdoll_rot = Vector3.ZERO
		var dt := 1.0 / 30.0
		ragdoll_vel.y -= 14.5 * dt
		current_pos += ragdoll_vel * dt
		if current_pos.y < 0.35:
			current_pos.y = 0.35
			ragdoll_vel.y = absf(ragdoll_vel.y) * 0.42
			ragdoll_vel.x *= 0.78
			ragdoll_vel.z *= 0.78
			ragdoll_ang *= 0.85
		ragdoll_rot += ragdoll_ang * dt
		position = current_pos
		rotation = Vector3(ragdoll_rot.x, current_yaw + ragdoll_rot.y, ragdoll_rot.z)
	else:
		if ragdoll_active:
			ragdoll_active = false
			current_pos.y = 0.0
			ragdoll_rot = Vector3.ZERO
		position = current_pos
		rotation = Vector3(0.0, current_yaw, 0.0)

	var anim_elapsed := maxf(0.0, t - _anim_start_t)
	_apply_body_animation(t, anim_elapsed, anim_name, intensity, listener_gesture)
	_apply_facial_expression(t, expr_name, current_lip_amp, current_viseme, look_target, has_look_target)
	_update_hand_prop(anim_name)
	_update_glitch_aura(t)


func _apply_body_animation(t: float, elapsed: float, anim: String, intensity: float, listener_gesture: String) -> void:
	# Default calm standing stance with subtle respiratory breathing
	var breathe := sin(t * 2.3 + float(seed_offset))
	var target := {
		"hips_y": breathe * 0.012,
		"hips_pitch": 0.0,
		"hips_roll": 0.0,
		"torso_pitch": breathe * 0.015,
		"torso_yaw": 0.0,
		"torso_roll": 0.0,
		"head_pitch": -breathe * 0.02,
		"head_yaw": 0.0,
		"head_roll": 0.0,
		"arm_l": Vector3(0.04, 0.0, 0.08),
		"forearm_l": Vector3(-0.18, 0.0, 0.0),
		"arm_r": Vector3(0.04, 0.0, -0.08),
		"forearm_r": Vector3(-0.18, 0.0, 0.0),
		"leg_l": Vector3.ZERO,
		"calf_l": Vector3.ZERO,
		"leg_r": Vector3.ZERO,
		"calf_r": Vector3.ZERO,
		"squash_y": 1.0 + breathe * 0.012,
	}

	var s := sin(t * 6.0 + float(seed_offset))
	var f := sin(t * 12.0 + float(seed_offset))
	var fast := sin(t * 18.0)

	match anim:
		"idle":
			target["arm_l"] = Vector3(0.04 + breathe * 0.03, 0.0, 0.08)
			target["arm_r"] = Vector3(0.04 - breathe * 0.03, 0.0, -0.08)
		"conversation_gesture":
			target["hips_y"] = absf(sin(t * 3.8)) * 0.018
			target["torso_yaw"] = sin(t * 2.5) * 0.08
			target["arm_l"] = Vector3(-0.55 + sin(t * 5.2) * 0.22, 0.12, 0.22)
			target["forearm_l"] = Vector3(-0.85 + sin(t * 5.2) * 0.25, 0.0, 0.0)
			target["arm_r"] = Vector3(-0.68 - sin(t * 4.7) * 0.26, -0.12, -0.20)
			target["forearm_r"] = Vector3(-0.95 - sin(t * 4.7) * 0.30, 0.0, 0.0)
			target["head_pitch"] = sin(t * 6.5) * 0.06
		"walk", "sneak":
			var spd := 5.5 if anim == "sneak" else 7.8
			var amp := 0.45 if anim == "sneak" else 0.58
			var w := sin(t * spd)
			var crouch := -0.14 if anim == "sneak" else 0.0
			target["hips_y"] = crouch + absf(w) * 0.04
			target["torso_pitch"] = -0.26 if anim == "sneak" else -0.06
			target["leg_l"] = Vector3(w * amp, 0.0, 0.0)
			target["calf_l"] = Vector3(maxf(0.0, -cos(t * spd)) * 0.65 + (0.35 if anim == "sneak" else 0.0), 0.0, 0.0)
			target["leg_r"] = Vector3(-w * amp, 0.0, 0.0)
			target["calf_r"] = Vector3(maxf(0.0, cos(t * spd)) * 0.65 + (0.35 if anim == "sneak" else 0.0), 0.0, 0.0)
			target["arm_l"] = Vector3(-w * amp * 0.85, 0.0, 0.12)
			target["forearm_l"] = Vector3(-0.65, 0.0, 0.0)
			target["arm_r"] = Vector3(w * amp * 0.85, 0.0, -0.12)
			target["forearm_r"] = Vector3(-0.65, 0.0, 0.0)
		"run", "sprint", "chase":
			var spd := 12.0 if anim == "run" else 15.5
			var r := sin(t * spd)
			target["hips_y"] = -0.05 + absf(r) * 0.09
			target["torso_pitch"] = -0.25
			target["squash_y"] = 1.0 + absf(r) * 0.06
			target["leg_l"] = Vector3(r * 0.92, 0.0, 0.0)
			target["calf_l"] = Vector3(maxf(0.0, -cos(t * spd)) * 1.15, 0.0, 0.0)
			target["leg_r"] = Vector3(-r * 0.92, 0.0, 0.0)
			target["calf_r"] = Vector3(maxf(0.0, cos(t * spd)) * 1.15, 0.0, 0.0)
			target["arm_l"] = Vector3(-r * 0.95, 0.0, 0.14)
			target["forearm_l"] = Vector3(-1.35, 0.0, 0.0)
			target["arm_r"] = Vector3(r * 0.95, 0.0, -0.14)
			target["forearm_r"] = Vector3(-1.35, 0.0, 0.0)
		"jump":
			# Anticipation squat (0..0.18s) -> airborne arc -> landing squash
			if elapsed < 0.18:
				target["hips_y"] = -0.16
				target["squash_y"] = 0.86
				target["leg_l"] = Vector3(-0.4, 0.0, 0.0)
				target["calf_l"] = Vector3(0.75, 0.0, 0.0)
				target["leg_r"] = Vector3(-0.4, 0.0, 0.0)
				target["calf_r"] = Vector3(0.75, 0.0, 0.0)
			else:
				var arc := absf(sin((elapsed - 0.18) * 5.2))
				target["hips_y"] = arc * 0.52
				target["squash_y"] = 1.0 + (arc - 0.3) * 0.18
				target["arm_l"] = Vector3(-2.1, 0.0, 0.35)
				target["arm_r"] = Vector3(-2.1, 0.0, -0.35)
				target["leg_l"] = Vector3(-0.25 * arc, 0.0, 0.0)
				target["calf_l"] = Vector3(0.6 * arc, 0.0, 0.0)
				target["leg_r"] = Vector3(0.25 * arc, 0.0, 0.0)
		"turn", "slow_turn":
			var rate := 1.6 if anim == "slow_turn" else 4.0
			target["torso_yaw"] = sin(elapsed * rate) * 0.65
			target["head_yaw"] = sin(elapsed * rate + 0.25) * 0.55
		"double_take":
			# Dramatic snap-turn + wide overshoot
			if elapsed < 0.22:
				target["head_yaw"] = lerpf(0.0, -0.45, elapsed / 0.22)
			elif elapsed < 0.48:
				target["head_yaw"] = lerpf(-0.45, 0.55, (elapsed - 0.22) / 0.26)
				target["squash_y"] = 1.12
				target["hips_y"] = 0.06
			else:
				target["head_yaw"] = lerpf(0.55, 0.0, minf(1.0, (elapsed - 0.48) / 0.45))
			target["arm_l"] = Vector3(-0.85, 0.0, 0.32)
			target["forearm_l"] = Vector3(-0.9, 0.0, 0.0)
		"sit", "interact_furniture":
			target["hips_y"] = -0.32
			target["leg_l"] = Vector3(-1.42, 0.0, 0.0)
			target["calf_l"] = Vector3(1.38, 0.0, 0.0)
			target["leg_r"] = Vector3(-1.42, 0.0, 0.0)
			target["calf_r"] = Vector3(1.38, 0.0, 0.0)
			target["arm_l"] = Vector3(-0.45, 0.0, 0.08)
			target["forearm_l"] = Vector3(-0.55, 0.0, 0.0)
			target["arm_r"] = Vector3(-0.45, 0.0, -0.08)
			target["forearm_r"] = Vector3(-0.55, 0.0, 0.0)
		"stand":
			target["hips_y"] = 0.03
		"crawl":
			target["hips_y"] = -0.46
			target["torso_pitch"] = -1.1
			target["head_pitch"] = 0.65
			target["arm_l"] = Vector3(-0.9 + s * 0.4, 0.0, 0.15)
			target["arm_r"] = Vector3(-0.9 - s * 0.4, 0.0, -0.15)
		"fall", "trip":
			target["hips_y"] = -0.38
			target["hips_pitch"] = -0.85
			target["squash_y"] = 0.88
			target["arm_l"] = Vector3(-1.6 + fast * 0.3, 0.0, 0.6)
			target["arm_r"] = Vector3(-1.6 - fast * 0.3, 0.0, -0.6)
			target["leg_l"] = Vector3(0.5, 0.0, 0.0)
			target["leg_r"] = Vector3(-0.4, 0.0, 0.0)
		"dance", "celebration", "victory_dance":
			var hop := absf(sin(t * 8.2))
			target["hips_y"] = hop * 0.16
			target["squash_y"] = 1.0 + (hop - 0.5) * 0.14
			target["torso_roll"] = sin(t * 4.1) * 0.20
			target["arm_l"] = Vector3(-2.25 + sin(t * 8.2) * 0.35, 0.0, 0.45)
			target["forearm_l"] = Vector3(-0.5, 0.0, 0.0)
			target["arm_r"] = Vector3(-2.25 - sin(t * 8.2) * 0.35, 0.0, -0.45)
			target["forearm_r"] = Vector3(-0.5, 0.0, 0.0)
			target["leg_l"] = Vector3(sin(t * 8.2) * 0.3, 0.0, 0.0)
			target["calf_l"] = Vector3(hop * 0.4, 0.0, 0.0)
			target["leg_r"] = Vector3(-sin(t * 8.2) * 0.3, 0.0, 0.0)
		"ragdoll":
			target["arm_l"] = Vector3(fast * 1.4, 0.0, 0.9)
			target["arm_r"] = Vector3(-fast * 1.4, 0.0, -0.9)
			target["leg_l"] = Vector3(fast * 1.2, 0.0, 0.3)
			target["leg_r"] = Vector3(-fast * 1.2, 0.0, -0.3)
		"teleport":
			target["hips_y"] = sin(t * 25.0) * 0.05
			target["torso_yaw"] = sin(t * 30.0) * 0.15
			target["squash_y"] = 1.15
		"laugh":
			target["hips_y"] = -0.04 + absf(f) * 0.06
			target["squash_y"] = 1.0 + f * 0.06
			target["torso_pitch"] = 0.24 + f * 0.14
			target["head_pitch"] = 0.28 + f * 0.16
			target["arm_l"] = Vector3(-0.5, 0.15, 0.25)
			target["forearm_l"] = Vector3(-0.85, 0.0, 0.0)
			target["arm_r"] = Vector3(-0.5, -0.15, -0.25)
			target["forearm_r"] = Vector3(-0.85, 0.0, 0.0)
		"cry":
			target["torso_pitch"] = -0.15
			target["head_pitch"] = -0.25 + sin(t * 10.0) * 0.06
			target["arm_l"] = Vector3(-1.1, 0.22, -0.2)
			target["forearm_l"] = Vector3(-1.2, 0.0, 0.25)
			target["arm_r"] = Vector3(-1.1, -0.22, 0.2)
			target["forearm_r"] = Vector3(-1.2, 0.0, -0.25)
		"panic", "fear":
			target["hips_y"] = absf(fast) * 0.07
			target["squash_y"] = 1.0 + fast * 0.05
			target["torso_roll"] = fast * 0.14
			target["head_yaw"] = fast * 0.30
			target["arm_l"] = Vector3(-2.3 + fast * 0.32, 0.0, 0.38)
			target["forearm_l"] = Vector3(-0.45, 0.0, 0.0)
			target["arm_r"] = Vector3(-2.3 - fast * 0.32, 0.0, -0.38)
			target["forearm_r"] = Vector3(-0.45, 0.0, 0.0)
		"anger", "frustration":
			target["torso_pitch"] = -0.20
			target["head_pitch"] = -0.14
			target["squash_y"] = 0.94
			target["arm_l"] = Vector3(-0.45, 0.0, 0.38)
			target["forearm_l"] = Vector3(-0.8, 0.0, 0.0)
			target["arm_r"] = Vector3(-1.25 + s * 0.24, 0.0, -0.14)
			target["forearm_r"] = Vector3(-0.4, 0.0, 0.0)
		"shock", "recoil_shock":
			# Anticipation recoil backward + follow-through settle
			var decay := exp(-elapsed * 2.2)
			target["hips_y"] = 0.10 * decay
			target["squash_y"] = 1.0 + 0.18 * decay
			target["torso_pitch"] = 0.28 * maxf(0.35, decay)
			target["head_pitch"] = 0.18
			target["arm_l"] = Vector3(-1.35, 0.0, 0.55)
			target["forearm_l"] = Vector3(-0.65, 0.0, 0.0)
			target["arm_r"] = Vector3(-1.35, 0.0, -0.55)
			target["forearm_r"] = Vector3(-0.65, 0.0, 0.0)
		"confusion", "shrug":
			target["head_roll"] = 0.30 if anim == "confusion" else -0.18
			target["arm_l"] = Vector3(-0.45, 0.25, 0.48)
			target["forearm_l"] = Vector3(-1.05, 0.0, -0.2)
			target["arm_r"] = Vector3(-0.55, -0.25, -0.48)
			target["forearm_r"] = Vector3(-1.05, 0.0, 0.2)
		"embarrassment":
			target["torso_pitch"] = -0.14
			target["head_pitch"] = -0.34
			target["squash_y"] = 0.94
			target["arm_l"] = Vector3(-0.9, 0.15, -0.15)
			target["forearm_l"] = Vector3(-1.0, 0.0, 0.0)
		"facepalm":
			target["head_pitch"] = -0.22
			target["arm_r"] = Vector3(-1.25, -0.15, 0.25)
			target["forearm_r"] = Vector3(-1.35, 0.0, 0.18)
			target["arm_l"] = Vector3(-0.2, 0.0, 0.16)
		"sarcastic_reaction", "stare_disbelief":
			target["torso_roll"] = 0.06
			target["head_roll"] = -0.16
			target["arm_l"] = Vector3(-0.42, 0.25, 0.28)
			target["forearm_l"] = Vector3(-1.25, 0.0, -0.35)
			target["arm_r"] = Vector3(-0.42, -0.25, -0.28)
			target["forearm_r"] = Vector3(-1.25, 0.0, 0.35)
		"point":
			target["torso_pitch"] = -0.12
			target["arm_r"] = Vector3(-1.55, 0.0, -0.05)
			target["forearm_r"] = Vector3(-0.1, 0.0, 0.0)
			target["arm_l"] = Vector3(-0.25, 0.0, 0.14)
		"wave":
			target["arm_r"] = Vector3(-2.35, 0.0, -0.42 + sin(t * 10.0) * 0.35)
			target["forearm_r"] = Vector3(-0.35, 0.0, sin(t * 10.0) * 0.25)
		"pick_up_object", "drop_object":
			target["hips_y"] = -0.18
			target["torso_pitch"] = -0.55
			target["leg_l"] = Vector3(-0.35, 0.0, 0.0)
			target["calf_l"] = Vector3(0.7, 0.0, 0.0)
			target["leg_r"] = Vector3(-0.35, 0.0, 0.0)
			target["calf_r"] = Vector3(0.7, 0.0, 0.0)
			target["arm_l"] = Vector3(-0.9, 0.0, 0.0)
			target["arm_r"] = Vector3(-0.9, 0.0, 0.0)
		"throw_object":
			target["torso_pitch"] = -0.22
			target["arm_r"] = Vector3(-1.7 + sin(t * 10.0) * 0.9, 0.0, -0.15)
		"open_door", "close_door", "push_object":
			target["torso_pitch"] = -0.22
			target["arm_l"] = Vector3(-1.15, 0.0, 0.1)
			target["arm_r"] = Vector3(-1.15, 0.0, -0.1)
		"shake_hands":
			target["arm_r"] = Vector3(-1.05 + sin(t * 8.0) * 0.15, 0.0, -0.05)
			target["forearm_r"] = Vector3(-0.35, 0.0, 0.0)
		"hug":
			target["arm_l"] = Vector3(-1.25, -0.42, 0.15)
			target["forearm_l"] = Vector3(-0.55, 0.0, 0.0)
			target["arm_r"] = Vector3(-1.25, 0.42, -0.15)
			target["forearm_r"] = Vector3(-0.55, 0.0, 0.0)
		"use_phone":
			target["head_pitch"] = -0.35
			target["arm_r"] = Vector3(-0.95, -0.15, 0.20)
			target["forearm_r"] = Vector3(-0.95, 0.0, 0.15)
		"eat_food":
			target["arm_r"] = Vector3(-0.95 + sin(t * 7.0) * 0.22, -0.12, 0.16)
			target["forearm_r"] = Vector3(-1.1 + sin(t * 7.0) * 0.25, 0.0, 0.0)
		"write":
			target["torso_pitch"] = -0.2
			target["head_pitch"] = -0.3
			target["arm_r"] = Vector3(-0.9 + sin(t * 12.0) * 0.12, -0.12, 0.1)
			target["forearm_r"] = Vector3(-0.7, 0.0, 0.0)
		"nod":
			target["head_pitch"] = -0.18 + sin(t * 7.5) * 0.18
		"shake_head":
			target["head_yaw"] = sin(t * 9.5) * 0.34

	# Listener reaction additive overlay when idle & another actor talks
	if not is_speaking and anim == "idle" and listener_gesture != "":
		if listener_gesture == "nod":
			target["head_pitch"] += -0.10 + sin(t * 6.5) * 0.14
		elif listener_gesture == "shake_head":
			target["head_yaw"] += sin(t * 8.0) * 0.25
		elif listener_gesture == "shrug":
			target["arm_l"] = Vector3(-0.4, 0.2, 0.38)
			target["forearm_l"] = Vector3(-0.95, 0.0, 0.0)
			target["arm_r"] = Vector3(-0.4, -0.2, -0.38)
			target["forearm_r"] = Vector3(-0.95, 0.0, 0.0)

	# Upper-body speaking gesticulation overlay
	if is_speaking and anim in ["idle", "sit", "stand"]:
		target["arm_l"] = Vector3(-0.45 + sin(t * 6.8) * 0.18, 0.1, 0.18)
		target["forearm_l"] = Vector3(-0.85 + cos(t * 6.8) * 0.2, 0.0, 0.0)
		target["arm_r"] = Vector3(-0.55 - sin(t * 6.2) * 0.22, -0.1, -0.18)
		target["forearm_r"] = Vector3(-0.95 - cos(t * 6.2) * 0.22, 0.0, 0.0)
		target["head_pitch"] += sin(t * 8.0) * 0.07

	# Grounded foot compensation when knees bend so character never floats or clips floor
	var thigh_len := 0.32
	var calf_len := 0.41
	var leg_l_ang := absf((target["leg_l"] as Vector3).x)
	var leg_r_ang := absf((target["leg_r"] as Vector3).x)
	var max_reach_drop := (thigh_len + calf_len) - maxf(
		thigh_len * cos(leg_l_ang) + calf_len * cos((target["calf_l"] as Vector3).x - leg_l_ang),
		thigh_len * cos(leg_r_ang) + calf_len * cos((target["calf_r"] as Vector3).x - leg_r_ang)
	)
	if not anim in ["jump", "crawl", "fall", "trip", "sit", "ragdoll"]:
		target["hips_y"] = clampf(float(target["hips_y"]) - maxf(0.0, max_reach_drop) * 0.55, -0.25, 0.20)

	# Smooth eased pose blending
	var blend := clampf(0.24 * intensity, 0.14, 0.42)
	pose_state["hips_y"] = lerpf(float(pose_state["hips_y"]), float(target["hips_y"]), blend)
	pose_state["torso_pitch"] = lerpf(float(pose_state["torso_pitch"]), float(target["torso_pitch"]), blend)
	pose_state["torso_yaw"] = lerpf(float(pose_state["torso_yaw"]), float(target["torso_yaw"]), blend)
	pose_state["torso_roll"] = lerpf(float(pose_state["torso_roll"]), float(target["torso_roll"]), blend)
	pose_state["head_pitch"] = lerpf(float(pose_state["head_pitch"]), float(target["head_pitch"]), blend)
	pose_state["head_yaw"] = lerpf(float(pose_state["head_yaw"]), float(target["head_yaw"]), blend)
	pose_state["head_roll"] = lerpf(float(pose_state["head_roll"]), float(target["head_roll"]), blend)
	pose_state["arm_l"] = (pose_state["arm_l"] as Vector3).lerp(target["arm_l"], blend)
	pose_state["forearm_l"] = (pose_state["forearm_l"] as Vector3).lerp(target["forearm_l"], blend)
	pose_state["arm_r"] = (pose_state["arm_r"] as Vector3).lerp(target["arm_r"], blend)
	pose_state["forearm_r"] = (pose_state["forearm_r"] as Vector3).lerp(target["forearm_r"], blend)
	pose_state["leg_l"] = (pose_state["leg_l"] as Vector3).lerp(target["leg_l"], blend)
	pose_state["calf_l"] = (pose_state["calf_l"] as Vector3).lerp(target["calf_l"], blend)
	pose_state["leg_r"] = (pose_state["leg_r"] as Vector3).lerp(target["leg_r"], blend)
	pose_state["calf_r"] = (pose_state["calf_r"] as Vector3).lerp(target["calf_r"], blend)
	pose_state["squash_y"] = lerpf(float(pose_state["squash_y"]), float(target["squash_y"]), blend)

	var sy := float(pose_state["squash_y"])
	var inv := 1.0 / sqrt(maxf(0.65, sy))
	root_visual.scale = Vector3(inv, sy, inv)

	skeleton.set_bone_pose_position(hips_idx, Vector3(0.0, 0.74 + float(pose_state["hips_y"]), 0.0))
	skeleton.set_bone_pose_rotation(hips_idx, Quaternion.from_euler(Vector3(float(target["hips_pitch"]), 0.0, float(target["hips_roll"]))))
	skeleton.set_bone_pose_rotation(torso_idx, Quaternion.from_euler(Vector3(float(pose_state["torso_pitch"]), float(pose_state["torso_yaw"]), float(pose_state["torso_roll"]))))
	skeleton.set_bone_pose_rotation(head_idx, Quaternion.from_euler(Vector3(float(pose_state["head_pitch"]), float(pose_state["head_yaw"]), float(pose_state["head_roll"]))))
	skeleton.set_bone_pose_rotation(arm_l_idx, Quaternion.from_euler(pose_state["arm_l"]))
	skeleton.set_bone_pose_rotation(forearm_l_idx, Quaternion.from_euler(pose_state["forearm_l"]))
	skeleton.set_bone_pose_rotation(arm_r_idx, Quaternion.from_euler(pose_state["arm_r"]))
	skeleton.set_bone_pose_rotation(forearm_r_idx, Quaternion.from_euler(pose_state["forearm_r"]))
	skeleton.set_bone_pose_rotation(leg_l_idx, Quaternion.from_euler(pose_state["leg_l"]))
	skeleton.set_bone_pose_rotation(calf_l_idx, Quaternion.from_euler(pose_state["calf_l"]))
	skeleton.set_bone_pose_rotation(leg_r_idx, Quaternion.from_euler(pose_state["leg_r"]))
	skeleton.set_bone_pose_rotation(calf_r_idx, Quaternion.from_euler(pose_state["calf_r"]))


func _apply_facial_expression(
	t: float,
	expr: String,
	lip_amp: float,
	viseme: String,
	look_target: Vector3,
	has_look_target: bool
) -> void:
	# Natural deterministic blinking
	var blink_phase := fmod(t + float(seed_offset) * 0.7, 3.1)
	var blinking := blink_phase > 2.95
	var lid_scale := 1.0 if blinking else 0.05

	var brow_l_rot := 0.0
	var brow_r_rot := 0.0
	var brow_y := 0.155
	var mouth_w := 0.95
	var mouth_h := 0.25
	var pupil_scale := 1.0
	var mouth_rot_z := 0.0

	tear_l.visible = false
	tear_r.visible = false
	blush_l.visible = false
	blush_r.visible = false

	match expr:
		"smile":
			brow_y = 0.168
			mouth_w = 1.26
			mouth_h = 0.52
		"frown":
			brow_l_rot = 0.20
			brow_r_rot = -0.20
			mouth_w = 0.85
			mouth_h = 0.22
		"shock", "wide_eyed", "panic":
			brow_y = 0.205
			pupil_scale = 0.62
			mouth_w = 0.82
			mouth_h = 1.42
			lid_scale = 0.02
		"angry", "determined":
			brow_l_rot = -0.36
			brow_r_rot = 0.36
			brow_y = 0.125
			mouth_w = 1.15
			mouth_h = 0.72 if expr == "angry" else 0.35
		"confused", "skeptical":
			brow_l_rot = 0.22
			brow_r_rot = -0.24
			brow_y = 0.165
			mouth_w = 0.72
			mouth_h = 0.30
			mouth_rot_z = 0.10
		"crying":
			brow_l_rot = 0.28
			brow_r_rot = -0.28
			mouth_w = 1.12
			mouth_h = 1.10
			tear_l.visible = true
			tear_r.visible = true
		"sarcastic", "smug":
			brow_l_rot = -0.20
			brow_r_rot = 0.14
			lid_scale = 0.40
			mouth_w = 1.08
			mouth_h = 0.32
			mouth_rot_z = -0.14
		"embarrassed":
			brow_l_rot = 0.18
			brow_r_rot = -0.18
			blush_l.visible = true
			blush_r.visible = true
			mouth_w = 0.68
			mouth_h = 0.24

	# Phoneme / Viseme lip-sync overrides strictly for the active speaking character!
	if is_speaking and lip_amp > 0.05:
		match viseme:
			"AA":
				mouth_w = lerpf(0.95, 1.25, lip_amp)
				mouth_h = lerpf(0.55, 1.55, lip_amp)
			"EE":
				mouth_w = lerpf(1.22, 1.48, lip_amp)
				mouth_h = lerpf(0.45, 0.85, lip_amp)
			"OO":
				mouth_w = lerpf(0.55, 0.72, lip_amp)
				mouth_h = lerpf(0.85, 1.45, lip_amp)
			"FV":
				mouth_w = 1.08
				mouth_h = 0.36
			"L":
				mouth_w = 0.92
				mouth_h = 0.75
			"M":
				mouth_w = 0.95
				mouth_h = 0.18
			_:
				mouth_h = maxf(0.28, 0.28 + lip_amp * 1.32)
				mouth_w = lerpf(0.86, 1.26, sin(t * 22.0) * 0.5 + 0.5)

	# Eye pupil tracking toward target inside local face bounds
	var gaze_offset := Vector2.ZERO
	if has_look_target:
		var local_target := face_rig.to_local(look_target)
		gaze_offset.x = clampf(local_target.x * 0.02, -0.024, 0.024)
		gaze_offset.y = clampf(local_target.y * 0.015, -0.016, 0.016)
	eye_l_pupil.position = Vector3(-0.135 + gaze_offset.x, 0.05 + gaze_offset.y, -0.012)
	eye_r_pupil.position = Vector3(0.135 + gaze_offset.x, 0.05 + gaze_offset.y, -0.012)

	lid_l.scale.y = lid_scale
	lid_r.scale.y = lid_scale
	brow_l.rotation.z = brow_l_rot
	brow_r.rotation.z = brow_r_rot
	brow_l.position.y = brow_y
	brow_r.position.y = brow_y
	eye_l_pupil.scale = Vector3(pupil_scale, pupil_scale, 1.0)
	eye_r_pupil.scale = Vector3(pupil_scale, pupil_scale, 1.0)
	mouth_group.scale = Vector3(mouth_w, mouth_h, 1.0)
	mouth_group.rotation.z = mouth_rot_z
	mouth_teeth.visible = mouth_h > 0.42
	mouth_tongue.visible = mouth_h > 0.72 and viseme != "EE"


func _update_hand_prop(anim: String) -> void:
	if anim == _last_prop_anim:
		return
	_last_prop_anim = anim
	for child in hand_prop_anchor.get_children():
		child.queue_free()

	if anim == "use_phone":
		_add_beveled(hand_prop_anchor, Vector3(0.12, 0.21, 0.025), Vector3.ZERO, _make_mat("#0F172A", 0.22, 0.3, Color.html("#38BDF8"), 0.75), Vector3.ZERO, 0.008)
	elif anim == "write":
		_add_beveled(hand_prop_anchor, Vector3(0.032, 0.25, 0.032), Vector3(0.0, 0.04, 0.0), _make_mat("#FACC15", 0.45), Vector3(35, 0, 0), 0.008)
	elif anim == "eat_food":
		_add_beveled(hand_prop_anchor, Vector3(0.17, 0.11, 0.17), Vector3.ZERO, _make_mat("#F97316", 0.55), Vector3.ZERO, 0.025)
	elif anim == "pick_up_object":
		_add_beveled(hand_prop_anchor, Vector3(0.24, 0.20, 0.22), Vector3(-0.1, 0.0, -0.05), _make_mat("#D97706", 0.62), Vector3.ZERO, 0.03)


func _update_glitch_aura(t: float) -> void:
	if glitch_cubes.is_empty():
		return
	for i in range(glitch_cubes.size()):
		var ang := t * 2.8 + float(i) * (TAU / float(glitch_cubes.size()))
		glitch_cubes[i].position = Vector3(cos(ang) * 0.58, 0.45 + sin(t * 4.0 + i) * 0.25, sin(ang) * 0.58)
		glitch_cubes[i].rotation = Vector3(t * 1.5, t * 2.1, float(i))
