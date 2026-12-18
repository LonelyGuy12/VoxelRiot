class_name BlockCharacter
extends Node3D

const MeshUtils = preload("res://scripts/mesh_utils.gd")
const TexLoader = preload("res://scripts/texture_loader.gd")
const TransformCtrl = preload("res://scripts/transformation_controller.gd")

## VoxelRiot 3.0 Reference-Driven Articulated Blocky Rig:
## - Beveled R15-style 11-bone humanoid skeleton with modular proportions
## - Pillow-generated clothing, denim, & sneaker PNG textures + chest/back panels
## - 15 layered procedural hairstyles & 20 modular accessories
## - Layered 2D transparent cartoon decal FaceRig (eyes, brows, mouths, visemes, FX)
## - Strict narration mouth discipline (mouth never flaps during external narration)
## - Generalized 14-state TransformationController (Shadow Silhouette, Glowing, Electrified, Giant, etc.)
## - 55+ layered comedy, locomotion, interaction, and superpower animations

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
var fx_quad: MeshInstance3D
var eyes_quad: MeshInstance3D
var brows_quad: MeshInstance3D
var mouth_quad: MeshInstance3D
var fx_mat: StandardMaterial3D
var eyes_mat: StandardMaterial3D
var brows_mat: StandardMaterial3D
var mouth_mat: StandardMaterial3D

var hand_prop_anchor: Node3D
var glitch_cubes: Array[MeshInstance3D] = []
var transform_ctrl: TransformCtrl

var current_anim: String = "idle"
var _prev_anim_track: String = "idle"
var _anim_start_t: float = 0.0
var current_expr: String = "neutral"
var current_lip_amp: float = 0.0
var current_viseme: String = "rest"
var is_speaking: bool = false
var is_external_narration: bool = false
var current_pos: Vector3 = Vector3.ZERO
var current_yaw: float = 0.0
var base_scale: Vector3 = Vector3.ONE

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

var ragdoll_active: bool = false
var ragdoll_vel: Vector3 = Vector3.ZERO
var ragdoll_ang: Vector3 = Vector3.ZERO
var ragdoll_rot: Vector3 = Vector3.ZERO
var _last_prop_key: String = ""


func setup(char_cfg: Dictionary, spawn_pos: Vector3, yaw_deg: float, char_seed: int = 0) -> void:
	character_id = str(char_cfg.get("id", "benny"))
	display_name = str(char_cfg.get("display_name", "Benny"))
	appearance = char_cfg.get("appearance", {})
	seed_offset = char_seed
	current_pos = spawn_pos
	current_yaw = deg_to_rad(yaw_deg)

	var scl: Array = appearance.get("scale", [1.0, 1.0, 1.0])
	if scl.size() == 3:
		base_scale = Vector3(float(scl[0]), float(scl[1]), float(scl[2]))

	position = current_pos
	rotation = Vector3(0.0, current_yaw, 0.0)
	scale = base_scale

	_build_skeleton_and_meshes()
	_build_animation_player()


func _make_mat(
	hex_color: String,
	roughness: float = 0.62,
	metallic: float = 0.02,
	emission: Color = Color.BLACK,
	emission_energy: float = 0.0,
	rim: float = 0.14,
	tex_rel: String = ""
) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	var loaded := TexLoader.load_tex(tex_rel) if not tex_rel.is_empty() else null
	if loaded != null:
		mat.albedo_texture = loaded
		mat.albedo_color = Color.WHITE
		mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	else:
		mat.albedo_color = Color.html(hex_color)
	mat.roughness = roughness
	mat.metallic = metallic
	if rim > 0.0:
		mat.rim_enabled = true
		mat.rim = rim
		mat.rim_tint = 0.25
	if emission_energy > 0.0:
		mat.emission_enabled = true
		mat.emission = emission
		mat.emission_energy_multiplier = emission_energy
	return mat


func _add_beveled(
	parent: Node3D,
	box_size: Vector3,
	pos: Vector3,
	mat: Material,
	rot_deg: Vector3 = Vector3.ZERO,
	bevel: float = 0.025,
	group: String = "body"
) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = MeshUtils.get_beveled_box(box_size, bevel)
	mi.material_override = mat
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	parent.add_child(mi)
	if transform_ctrl != null and group != "skip":
		transform_ctrl.register_body_mesh(mi, group)
	return mi


func _add_box(
	parent: Node3D,
	box_size: Vector3,
	pos: Vector3,
	mat: Material,
	rot_deg: Vector3 = Vector3.ZERO,
	group: String = "body"
) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	mesh.size = box_size
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	parent.add_child(mi)
	if transform_ctrl != null and group != "skip":
		transform_ctrl.register_body_mesh(mi, group)
	return mi


func _add_decal_quad(
	parent: Node3D,
	qsize: Vector2,
	pos: Vector3,
	rot_deg: Vector3,
	mat: Material,
	group: String = "body"
) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = qsize
	mi.mesh = q
	mi.material_override = mat
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	if transform_ctrl != null and group != "skip":
		transform_ctrl.register_body_mesh(mi, group)
	return mi


func _attach_bone(bone_name: String) -> BoneAttachment3D:
	var att := BoneAttachment3D.new()
	att.name = "Attach_" + bone_name
	att.bone_name = bone_name
	skeleton.add_child(att)
	return att


func _default_outfit_for(cid: String) -> String:
	match cid:
		"benny":
			return "hoodie_blue"
		"bob":
			return "jacket_olive"
		"mia":
			return "hoodie_lavender"
		"mr_block":
			return "suit_charcoal"
		"glitch":
			return "cyber_cyan"
		"maya":
			return "jacket_yellow"
		"leo":
			return "tshirt_sky"
		"coach_brick":
			return "jacket_crimson"
		"principal_cube":
			return "suit_plum"
		"ms_pixel":
			return "lab_white"
		_:
			return "hoodie_blue"


func _build_skeleton_and_meshes() -> void:
	root_visual = Node3D.new()
	root_visual.name = "VisualRoot"
	add_child(root_visual)

	skeleton = Skeleton3D.new()
	skeleton.name = "BlockSkeleton"
	root_visual.add_child(skeleton)

	transform_ctrl = TransformCtrl.new()
	transform_ctrl.setup(self, root_visual)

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
	skeleton.set_bone_rest(arm_l_idx, Transform3D(Basis(), Vector3(-0.42, 0.59, 0.0)))

	forearm_l_idx = skeleton.add_bone("forearm_l")
	skeleton.set_bone_parent(forearm_l_idx, arm_l_idx)
	skeleton.set_bone_rest(forearm_l_idx, Transform3D(Basis(), Vector3(0.0, -0.32, 0.0)))

	arm_r_idx = skeleton.add_bone("arm_r")
	skeleton.set_bone_parent(arm_r_idx, torso_idx)
	skeleton.set_bone_rest(arm_r_idx, Transform3D(Basis(), Vector3(0.42, 0.59, 0.0)))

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

	var body_type := str(appearance.get("body_type", "standard"))
	var torso_w := 0.64
	var arm_w := 0.25
	match body_type:
		"bulky":
			torso_w = 0.72
			arm_w = 0.28
		"slim", "kid":
			torso_w = 0.59
			arm_w = 0.23

	var skin_hex := str(appearance.get("skin_color", "#F3C69F"))
	var torso_hex := str(appearance.get("torso_color", "#2563EB"))
	var leg_hex := str(appearance.get("leg_color", "#1E3A8A"))
	var accent_hex := str(appearance.get("accent_color", "#60A5FA"))
	var hair_hex := str(appearance.get("hair_color", "#5C3A21"))
	var outfit_id := str(appearance.get("outfit_preset", ""))
	if outfit_id.is_empty():
		outfit_id = _default_outfit_for(character_id)
	var pants_id := str(appearance.get("pants_preset", "denim_blue"))
	var shoe_id := str(appearance.get("shoe_preset", "slate"))
	var accessories: Array = appearance.get("accessories", [])
	if accessories.has("red_sneakers"):
		shoe_id = "red"

	var skin_mat := _make_mat(skin_hex, 0.52, 0.01, Color.BLACK, 0.0, 0.14)
	var torso_mat := _make_mat(torso_hex, 0.76, 0.02, Color.BLACK, 0.0, 0.16, "outfits/fabric_%s.png" % outfit_id)
	var chest_panel_mat := _make_mat(torso_hex, 0.76, 0.02, Color.BLACK, 0.0, 0.12, "outfits/chest_%s.png" % outfit_id)
	var leg_mat := _make_mat(leg_hex, 0.78, 0.02, Color.BLACK, 0.0, 0.14, "outfits/pants_%s.png" % pants_id)
	var accent_mat := _make_mat(accent_hex, 0.45, 0.06, Color.BLACK, 0.0, 0.22)
	var hair_mat := _make_mat(hair_hex, 0.68, 0.03)
	var cuff_mat := _make_mat("#F8FAFC", 0.62)
	var shoe_mat := _make_mat("#1E293B", 0.45, 0.04, Color.BLACK, 0.0, 0.12, "outfits/shoe_%s.png" % shoe_id)
	var sole_mat := _make_mat("#F8FAFC", 0.50)

	# Modular Beveled Torso + High-Resolution Front/Back Clothing Decal Panels
	var torso_att := _attach_bone("torso")
	_add_beveled(torso_att, Vector3(torso_w, 0.66, 0.36), Vector3(0.0, 0.34, 0.0), torso_mat, Vector3.ZERO, 0.035)
	_add_decal_quad(torso_att, Vector2(torso_w * 0.88, 0.58), Vector3(0.0, 0.34, -0.183), Vector3(0, 180, 0), chest_panel_mat)
	_add_decal_quad(torso_att, Vector2(torso_w * 0.88, 0.58), Vector3(0.0, 0.34, 0.183), Vector3.ZERO, torso_mat)

	# Modular Torso Accessories
	if accessories.has("red_tie"):
		_add_beveled(torso_att, Vector3(0.11, 0.10, 0.035), Vector3(0.0, 0.58, -0.195), _make_mat("#B91C1C", 0.45), Vector3.ZERO, 0.01)
		_add_beveled(torso_att, Vector3(0.10, 0.38, 0.032), Vector3(0.0, 0.38, -0.192), _make_mat("#DC2626", 0.42), Vector3.ZERO, 0.01)
	if accessories.has("bowtie"):
		_add_beveled(torso_att, Vector3(0.18, 0.08, 0.04), Vector3(0.0, 0.61, -0.196), _make_mat("#DC2626", 0.42), Vector3.ZERO, 0.01)
	if accessories.has("gold_chain"):
		_add_beveled(torso_att, Vector3(0.32, 0.055, 0.03), Vector3(0.0, 0.55, -0.192), _make_mat("#FACC15", 0.25, 0.72), Vector3.ZERO, 0.01)
	if accessories.has("backpack_strap"):
		_add_beveled(torso_att, Vector3(0.50, 0.52, 0.24), Vector3(0.0, 0.34, 0.28), _make_mat("#B45309", 0.68), Vector3.ZERO, 0.04)
		_add_beveled(torso_att, Vector3(0.38, 0.22, 0.08), Vector3(0.0, 0.24, 0.38), _make_mat("#92400E", 0.7), Vector3.ZERO, 0.025)
		_add_beveled(torso_att, Vector3(0.08, 0.65, 0.40), Vector3(-0.18, 0.35, 0.0), _make_mat("#92400E", 0.7), Vector3.ZERO, 0.015)
		_add_beveled(torso_att, Vector3(0.08, 0.65, 0.40), Vector3(0.18, 0.35, 0.0), _make_mat("#92400E", 0.7), Vector3.ZERO, 0.015)
	if accessories.has("cape"):
		_add_beveled(torso_att, Vector3(0.68, 0.92, 0.05), Vector3(0.0, 0.16, 0.24), _make_mat("#B91C1C", 0.65), Vector3(8, 0, 0), 0.015)

	# Upper + Forearms + Sleeved Cuff + Articulated Block Hands
	for arm_cfg in [["arm_l", "forearm_l", 0.08, 1.0], ["arm_r", "forearm_r", -0.08, -1.0]]:
		var u_att := _attach_bone(arm_cfg[0])
		_add_beveled(u_att, Vector3(arm_w, 0.20, arm_w), Vector3(0.01 * arm_cfg[3], -0.02, 0.0), torso_mat, Vector3.ZERO, 0.045)
		_add_beveled(u_att, Vector3(arm_w, 0.34, arm_w + 0.01), Vector3(0.0, -0.15, 0.0), torso_mat, Vector3.ZERO, 0.03)
		var f_att := _attach_bone(arm_cfg[1])
		_add_beveled(f_att, Vector3(arm_w * 0.94, 0.20, arm_w * 0.94), Vector3(0.0, -0.10, 0.0), torso_mat, Vector3.ZERO, 0.026)
		_add_beveled(f_att, Vector3(arm_w * 0.98, 0.05, arm_w * 0.98), Vector3(0.0, -0.20, 0.0), cuff_mat, Vector3.ZERO, 0.01)
		_add_beveled(f_att, Vector3(arm_w * 0.84, 0.17, arm_w * 0.86), Vector3(0.0, -0.27, -0.01), skin_mat, Vector3.ZERO, 0.028)
		_add_beveled(f_att, Vector3(0.055, 0.085, 0.055), Vector3(float(arm_cfg[2]), -0.26, -0.07), skin_mat, Vector3.ZERO, 0.012)
		if arm_cfg[1] == "forearm_r":
			hand_prop_anchor = Node3D.new()
			hand_prop_anchor.position = Vector3(0.0, -0.32, -0.13)
			f_att.add_child(hand_prop_anchor)

	# Thighs + Calves + Striped Sneakers
	for side_cfg in [["leg_l", "calf_l"], ["leg_r", "calf_r"]]:
		var thigh_att := _attach_bone(side_cfg[0])
		_add_beveled(thigh_att, Vector3(0.27, 0.34, 0.29), Vector3(0.0, -0.16, 0.0), leg_mat, Vector3.ZERO, 0.03)
		var calf_att := _attach_bone(side_cfg[1])
		_add_beveled(calf_att, Vector3(0.25, 0.28, 0.27), Vector3(0.0, -0.14, 0.0), leg_mat, Vector3.ZERO, 0.028)
		_add_beveled(calf_att, Vector3(0.275, 0.115, 0.355), Vector3(0.0, -0.32, -0.035), shoe_mat, Vector3.ZERO, 0.022)
		_add_beveled(calf_att, Vector3(0.285, 0.045, 0.37), Vector3(0.0, -0.39, -0.035), sole_mat, Vector3.ZERO, 0.01)

	# Beveled Head + Neck + Ears + Hair (15 styles) + FaceRig (2D Transparent Decals)
	head_mount = _attach_bone("head")
	_add_beveled(head_mount, Vector3(0.24, 0.10, 0.24), Vector3(0.0, 0.01, 0.0), skin_mat, Vector3.ZERO, 0.03)
	_add_beveled(head_mount, Vector3(0.58, 0.56, 0.54), Vector3(0.0, 0.29, 0.0), skin_mat, Vector3.ZERO, 0.065)
	_add_box(head_mount, Vector3(0.052, 0.13, 0.082), Vector3(-0.30, 0.29, 0.01), skin_mat)
	_add_box(head_mount, Vector3(0.052, 0.13, 0.082), Vector3(0.30, 0.29, 0.01), skin_mat)

	_build_hair_and_hats(head_mount, str(appearance.get("hair_style", "messy_tuft")), hair_mat, accent_mat, accessories)
	_build_face_rig(head_mount, accessories)

	if bool(appearance.get("glitch_fx", false)):
		_build_glitch_aura(torso_att, accent_mat)


func _build_hair_and_hats(parent: Node3D, style: String, hair_mat: Material, accent_mat: Material, accessories: Array) -> void:
	match style:
		"messy_tuft", "side_part_dad":
			_add_beveled(parent, Vector3(0.62, 0.15, 0.58), Vector3(0.0, 0.56, 0.01), hair_mat, Vector3.ZERO, 0.04, "hair")
			_add_beveled(parent, Vector3(0.24, 0.15, 0.24), Vector3(-0.12, 0.65, -0.09), hair_mat, Vector3(12, 0, 15), 0.035, "hair")
			_add_beveled(parent, Vector3(0.20, 0.13, 0.22), Vector3(0.15, 0.64, 0.04), hair_mat, Vector3(-10, 0, -18), 0.03, "hair")
			_add_beveled(parent, Vector3(0.18, 0.15, 0.11), Vector3(-0.15, 0.49, -0.25), hair_mat, Vector3(18, 0, -16), 0.025, "hair")
			_add_beveled(parent, Vector3(0.16, 0.14, 0.11), Vector3(0.02, 0.50, -0.255), hair_mat, Vector3(20, 0, 12), 0.025, "hair")
			_add_beveled(parent, Vector3(0.17, 0.14, 0.11), Vector3(0.17, 0.49, -0.25), hair_mat, Vector3(18, 0, 18), 0.025, "hair")
		"spiky_crop":
			_add_beveled(parent, Vector3(0.60, 0.13, 0.56), Vector3(0.0, 0.56, 0.01), hair_mat, Vector3.ZERO, 0.035, "hair")
			for i in range(-1, 2):
				_add_beveled(parent, Vector3(0.16, 0.17, 0.18), Vector3(i * 0.16, 0.64, -0.04), hair_mat, Vector3(-14, 0, i * -12), 0.03, "hair")
		"sleek_bob":
			_add_beveled(parent, Vector3(0.64, 0.15, 0.60), Vector3(0.0, 0.57, 0.02), hair_mat, Vector3.ZERO, 0.045, "hair")
			_add_beveled(parent, Vector3(0.11, 0.45, 0.52), Vector3(-0.32, 0.34, 0.04), hair_mat, Vector3.ZERO, 0.03, "hair")
			_add_beveled(parent, Vector3(0.11, 0.45, 0.52), Vector3(0.32, 0.34, 0.04), hair_mat, Vector3.ZERO, 0.03, "hair")
			_add_beveled(parent, Vector3(0.64, 0.47, 0.13), Vector3(0.0, 0.33, 0.27), hair_mat, Vector3.ZERO, 0.035, "hair")
		"flat_top_gray", "buzz_fade":
			_add_beveled(parent, Vector3(0.62, 0.14, 0.57), Vector3(0.0, 0.56, 0.02), hair_mat, Vector3.ZERO, 0.03, "hair")
			_add_beveled(parent, Vector3(0.10, 0.24, 0.44), Vector3(-0.30, 0.42, 0.08), hair_mat, Vector3.ZERO, 0.025, "hair")
			_add_beveled(parent, Vector3(0.10, 0.24, 0.44), Vector3(0.30, 0.42, 0.08), hair_mat, Vector3.ZERO, 0.025, "hair")
		"voxel_crown":
			var glow_mat := _make_mat("#22D3EE", 0.22, 0.15, Color.html("#22D3EE"), 1.8)
			_add_beveled(parent, Vector3(0.60, 0.12, 0.56), Vector3(0.0, 0.56, 0.0), hair_mat, Vector3.ZERO, 0.03, "hair")
			_add_beveled(parent, Vector3(0.13, 0.18, 0.13), Vector3(-0.18, 0.67, -0.10), glow_mat, Vector3.ZERO, 0.02, "hair")
			_add_beveled(parent, Vector3(0.15, 0.22, 0.15), Vector3(0.0, 0.69, 0.0), accent_mat, Vector3.ZERO, 0.025, "hair")
			_add_beveled(parent, Vector3(0.13, 0.18, 0.13), Vector3(0.18, 0.67, 0.10), glow_mat, Vector3.ZERO, 0.02, "hair")
		"pigtails", "twin_braids":
			_add_beveled(parent, Vector3(0.62, 0.15, 0.58), Vector3(0.0, 0.56, 0.01), hair_mat, Vector3.ZERO, 0.04, "hair")
			_add_beveled(parent, Vector3(0.18, 0.28, 0.18), Vector3(-0.36, 0.52, 0.06), hair_mat, Vector3(0, 0, 18), 0.04, "hair")
			_add_beveled(parent, Vector3(0.18, 0.28, 0.18), Vector3(0.36, 0.52, 0.06), hair_mat, Vector3(0, 0, -18), 0.04, "hair")
		"high_bun", "ponytail":
			_add_beveled(parent, Vector3(0.62, 0.15, 0.58), Vector3(0.0, 0.56, 0.01), hair_mat, Vector3.ZERO, 0.04, "hair")
			_add_beveled(parent, Vector3(0.24, 0.22, 0.24), Vector3(0.0, 0.69, 0.06), hair_mat, Vector3.ZERO, 0.06, "hair")
		"curly_fro":
			_add_beveled(parent, Vector3(0.76, 0.34, 0.72), Vector3(0.0, 0.62, 0.03), hair_mat, Vector3.ZERO, 0.09, "hair")
		"emo_bangs", "wavy_surfer":
			_add_beveled(parent, Vector3(0.62, 0.15, 0.58), Vector3(0.0, 0.56, 0.01), hair_mat, Vector3.ZERO, 0.04, "hair")
			_add_beveled(parent, Vector3(0.38, 0.18, 0.09), Vector3(-0.10, 0.48, -0.25), hair_mat, Vector3(12, 0, -16), 0.02, "hair")
		"bald_gleam":
			pass

	var cap_patch_mat := _make_mat("#111827", 0.45, 0.05, Color.BLACK, 0.0, 0.05, "env/cap_patch_vr.png")
	if accessories.has("backward_cap"):
		var cap_mat := _make_mat("#111827", 0.55)
		_add_beveled(parent, Vector3(0.63, 0.17, 0.59), Vector3(0.0, 0.59, 0.02), cap_mat, Vector3.ZERO, 0.04, "hair")
		_add_beveled(parent, Vector3(0.46, 0.045, 0.28), Vector3(0.0, 0.55, 0.37), _make_mat("#1F2937", 0.55), Vector3.ZERO, 0.015, "hair")
		_add_decal_quad(parent, Vector2(0.28, 0.13), Vector3(0.0, 0.59, -0.28), Vector3(0, 180, 0), cap_patch_mat, "hair")
	elif accessories.has("forward_cap"):
		var cap_mat := _make_mat("#1E293B", 0.55)
		_add_beveled(parent, Vector3(0.63, 0.17, 0.59), Vector3(0.0, 0.59, 0.01), cap_mat, Vector3.ZERO, 0.04, "hair")
		_add_beveled(parent, Vector3(0.48, 0.045, 0.30), Vector3(0.0, 0.55, -0.37), _make_mat("#0F172A", 0.55), Vector3(-6, 0, 0), 0.015, "hair")
		_add_decal_quad(parent, Vector2(0.28, 0.13), Vector3(0.0, 0.60, -0.29), Vector3(0, 180, 0), cap_patch_mat, "hair")
	elif accessories.has("beanie"):
		_add_beveled(parent, Vector3(0.63, 0.20, 0.58), Vector3(0.0, 0.60, 0.01), _make_mat("#0F766E", 0.72), Vector3.ZERO, 0.05, "hair")
		_add_beveled(parent, Vector3(0.66, 0.09, 0.61), Vector3(0.0, 0.52, 0.01), _make_mat("#14B8A6", 0.72), Vector3.ZERO, 0.025, "hair")
	elif accessories.has("top_hat"):
		var blk := _make_mat("#0F172A", 0.42)
		_add_beveled(parent, Vector3(0.76, 0.045, 0.76), Vector3(0.0, 0.56, 0.0), blk, Vector3.ZERO, 0.015, "hair")
		_add_beveled(parent, Vector3(0.50, 0.34, 0.50), Vector3(0.0, 0.74, 0.0), blk, Vector3.ZERO, 0.03, "hair")
	elif accessories.has("wizard_hat"):
		var wiz := _make_mat("#581C87", 0.55)
		_add_beveled(parent, Vector3(0.84, 0.05, 0.84), Vector3(0.0, 0.56, 0.0), wiz, Vector3.ZERO, 0.02, "hair")
		_add_beveled(parent, Vector3(0.46, 0.28, 0.46), Vector3(0.0, 0.72, 0.0), wiz, Vector3.ZERO, 0.03, "hair")
		_add_beveled(parent, Vector3(0.24, 0.26, 0.24), Vector3(0.0, 0.94, 0.04), _make_mat("#FACC15", 0.35), Vector3(8, 0, 0), 0.03, "hair")

	if accessories.has("headphones"):
		var hp := _make_mat("#1E293B", 0.32, 0.25)
		var cup := _make_mat("#38BDF8", 0.28, 0.12)
		_add_beveled(parent, Vector3(0.68, 0.06, 0.10), Vector3(0.0, 0.64, 0.0), hp, Vector3.ZERO, 0.02, "hair")
		_add_beveled(parent, Vector3(0.10, 0.22, 0.20), Vector3(-0.34, 0.30, 0.0), cup, Vector3.ZERO, 0.03, "hair")
		_add_beveled(parent, Vector3(0.10, 0.22, 0.20), Vector3(0.34, 0.30, 0.0), cup, Vector3.ZERO, 0.03, "hair")
	if accessories.has("wifi_antenna"):
		var ant := _make_mat("#94A3B8", 0.25, 0.7)
		var tip := _make_mat("#22D3EE", 0.2, 0.1, Color.html("#22D3EE"), 2.0)
		_add_beveled(parent, Vector3(0.04, 0.26, 0.04), Vector3(0.0, 0.70, 0.0), ant, Vector3.ZERO, 0.008, "hair")
		_add_beveled(parent, Vector3(0.10, 0.10, 0.10), Vector3(0.0, 0.86, 0.0), tip, Vector3.ZERO, 0.03, "hair")
	if accessories.has("halo_ring"):
		_add_beveled(parent, Vector3(0.46, 0.045, 0.46), Vector3(0.0, 0.86, 0.0), _make_mat("#FDE047", 0.2, 0.3, Color.html("#FACC15"), 1.6), Vector3.ZERO, 0.015, "hair")


func _make_face_layer_mat() -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = Color.WHITE
	mat.roughness = 0.82
	mat.metallic = 0.0
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	return mat


func _build_face_rig(parent: Node3D, accessories: Array) -> void:
	face_rig = Node3D.new()
	face_rig.name = "FaceRig"
	face_rig.position = Vector3(0.0, 0.29, -0.273)
	parent.add_child(face_rig)

	fx_mat = _make_face_layer_mat()
	eyes_mat = _make_face_layer_mat()
	brows_mat = _make_face_layer_mat()
	mouth_mat = _make_face_layer_mat()

	fx_mat.render_priority = 1
	eyes_mat.render_priority = 2
	brows_mat.render_priority = 3
	mouth_mat.render_priority = 4

	fx_quad = _add_decal_quad(face_rig, Vector2(0.52, 0.50), Vector3(0.0, 0.0, -0.002), Vector3(0, 180, 0), fx_mat, "skip")
	eyes_quad = _add_decal_quad(face_rig, Vector2(0.47, 0.24), Vector3(0.0, 0.055, -0.005), Vector3(0, 180, 0), eyes_mat, "skip")
	brows_quad = _add_decal_quad(face_rig, Vector2(0.47, 0.15), Vector3(0.0, 0.158, -0.007), Vector3(0, 180, 0), brows_mat, "skip")
	mouth_quad = _add_decal_quad(face_rig, Vector2(0.41, 0.21), Vector3(0.0, -0.145, -0.009), Vector3(0, 180, 0), mouth_mat, "skip")

	if accessories.has("round_glasses") or accessories.has("sunglasses") or accessories.has("lab_goggles"):
		var frame_mat := _make_mat("#0F172A" if not accessories.has("lab_goggles") else "#38BDF8", 0.22, 0.35)
		_add_beveled(face_rig, Vector3(0.16, 0.015, 0.025), Vector3(-0.115, 0.11, -0.015), frame_mat, Vector3.ZERO, 0.005, "eyewear")
		_add_beveled(face_rig, Vector3(0.16, 0.015, 0.025), Vector3(-0.115, -0.015, -0.015), frame_mat, Vector3.ZERO, 0.005, "eyewear")
		_add_beveled(face_rig, Vector3(0.16, 0.015, 0.025), Vector3(0.115, 0.11, -0.015), frame_mat, Vector3.ZERO, 0.005, "eyewear")
		_add_beveled(face_rig, Vector3(0.16, 0.015, 0.025), Vector3(0.115, -0.015, -0.015), frame_mat, Vector3.ZERO, 0.005, "eyewear")
		_add_beveled(face_rig, Vector3(0.07, 0.015, 0.025), Vector3(0.0, 0.055, -0.015), frame_mat, Vector3.ZERO, 0.005, "eyewear")
	if accessories.has("mustache"):
		var m_mat := _make_mat(str(appearance.get("hair_color", "#4A2E1B")), 0.65)
		_add_beveled(face_rig, Vector3(0.24, 0.048, 0.032), Vector3(0.0, -0.055, -0.015), m_mat, Vector3.ZERO, 0.014, "eyewear")
	if accessories.has("neon_visor"):
		var visor_mat := _make_mat("#06B6D4", 0.08, 0.25, Color.html("#22D3EE"), 1.3)
		visor_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		visor_mat.albedo_color.a = 0.42
		_add_beveled(face_rig, Vector3(0.46, 0.13, 0.03), Vector3(0.0, 0.055, -0.02), visor_mat, Vector3.ZERO, 0.01, "eyewear")

	_apply_facial_expression(0.0, "neutral", 0.0, "rest", Vector3.ZERO, false, false, false)


func _build_glitch_aura(parent: Node3D, accent_mat: Material) -> void:
	var neon := _make_mat("#22D3EE", 0.18, 0.2, Color.html("#22D3EE"), 2.2)
	_add_beveled(parent, Vector3(0.18, 0.18, 0.05), Vector3(0.0, 0.36, -0.185), neon, Vector3(0, 0, 45), 0.01, "skip")
	for i in range(5):
		var c := _add_beveled(parent, Vector3(0.085, 0.085, 0.085), Vector3(0.0, 0.5, 0.0), neon if i % 2 == 0 else accent_mat, Vector3.ZERO, 0.012, "skip")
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
	listener_gesture: String = "",
	transform_name: String = "none",
	transform_color: String = "",
	held_prop: String = "",
	external_narration: bool = false
) -> void:
	if anim_name != _prev_anim_track:
		_prev_anim_track = anim_name
		_anim_start_t = t

	current_anim = anim_name
	current_expr = expr_name
	is_external_narration = external_narration
	is_speaking = speaking and (not external_narration)
	current_lip_amp = clampf(lip_amp if is_speaking else 0.0, 0.0, 1.0)
	current_viseme = viseme_shape if is_speaking else "rest"

	transform_ctrl.set_transformation(transform_name, intensity, transform_color)
	var tf_info: Dictionary = transform_ctrl.update(t)
	var tf_scale: Vector3 = tf_info.get("scale_mult", Vector3.ONE)
	var tf_hover: float = float(tf_info.get("y_hover", 0.0))
	var is_shadow: bool = bool(tf_info.get("is_shadow", false))
	var use_glow_eyes: bool = bool(tf_info.get("use_glow_eyes", false))

	if anim_name in ["walk", "run", "sprint", "chase", "sneak", "crawl", "teleport"]:
		var move_speed := 0.20 if anim_name in ["walk", "sneak"] else 0.44
		if anim_name == "teleport":
			current_pos = target_pos
		else:
			current_pos = current_pos.lerp(target_pos, move_speed)
	elif anim_name != "ragdoll":
		current_pos = current_pos.lerp(target_pos, 0.18)

	if has_look_target and anim_name != "ragdoll":
		var dir := look_target - current_pos
		dir.y = 0.0
		if dir.length() > 0.05:
			var desired_yaw := atan2(-dir.x, -dir.z)
			current_yaw = lerp_angle(current_yaw, desired_yaw, 0.22)

	if anim_name == "ragdoll" or anim_name == "knockback":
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
		position = current_pos + Vector3(0.0, tf_hover, 0.0)
		rotation = Vector3(ragdoll_rot.x, current_yaw + ragdoll_rot.y, ragdoll_rot.z)
	else:
		if ragdoll_active:
			ragdoll_active = false
			current_pos.y = 0.0
			ragdoll_rot = Vector3.ZERO
		position = current_pos + Vector3(0.0, tf_hover, 0.0)
		rotation = Vector3(0.0, current_yaw, 0.0)

	scale = base_scale * tf_scale

	var anim_elapsed := maxf(0.0, t - _anim_start_t)
	_apply_body_animation(t, anim_elapsed, anim_name, intensity, listener_gesture)
	_apply_facial_expression(t, expr_name, current_lip_amp, current_viseme, look_target, has_look_target, is_shadow, use_glow_eyes)
	_update_hand_prop(held_prop if not held_prop.is_empty() else anim_name)
	_update_glitch_aura(t)


func _apply_body_animation(t: float, elapsed: float, anim: String, intensity: float, listener_gesture: String) -> void:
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
		"idle", "land", "wake_up":
			target["arm_l"] = Vector3(0.04 + breathe * 0.03, 0.0, 0.08)
			target["arm_r"] = Vector3(0.04 - breathe * 0.03, 0.0, -0.08)
		"conversation_gesture", "explain", "stage_performance":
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
		"run", "sprint", "chase", "stumble":
			var spd := 12.0 if anim == "run" else 15.5
			var r := sin(t * spd)
			target["hips_y"] = -0.05 + absf(r) * 0.09
			target["torso_pitch"] = -0.25 if anim != "stumble" else -0.35
			target["squash_y"] = 1.0 + absf(r) * 0.06
			target["leg_l"] = Vector3(r * 0.92, 0.0, 0.0)
			target["calf_l"] = Vector3(maxf(0.0, -cos(t * spd)) * 1.15, 0.0, 0.0)
			target["leg_r"] = Vector3(-r * 0.92, 0.0, 0.0)
			target["calf_r"] = Vector3(maxf(0.0, cos(t * spd)) * 1.15, 0.0, 0.0)
			target["arm_l"] = Vector3(-r * 0.95, 0.0, 0.14)
			target["forearm_l"] = Vector3(-1.35, 0.0, 0.0)
			target["arm_r"] = Vector3(r * 0.95, 0.0, -0.14)
			target["forearm_r"] = Vector3(-1.35, 0.0, 0.0)
		"jump", "levitation", "transformation", "superpower_activation", "energy_charging":
			if anim == "levitation" or anim == "transformation" or anim == "superpower_activation":
				target["hips_y"] = 0.42 + sin(t * 3.8) * 0.08
				target["squash_y"] = 1.06 + sin(t * 7.0) * 0.04
				target["torso_pitch"] = 0.14
				target["head_pitch"] = 0.20
				target["arm_l"] = Vector3(-2.15, 0.0, 0.55)
				target["forearm_l"] = Vector3(-0.3, 0.0, 0.0)
				target["arm_r"] = Vector3(-2.15, 0.0, -0.55)
				target["forearm_r"] = Vector3(-0.3, 0.0, 0.0)
			elif anim == "energy_charging":
				target["hips_y"] = -0.12
				target["squash_y"] = 0.92 + sin(t * 22.0) * 0.04
				target["torso_pitch"] = -0.18
				target["arm_l"] = Vector3(-0.85, 0.0, 0.45)
				target["forearm_l"] = Vector3(-1.2, 0.0, 0.0)
				target["arm_r"] = Vector3(-0.85, 0.0, -0.45)
				target["forearm_r"] = Vector3(-1.2, 0.0, 0.0)
			else:
				var arc := absf(sin(maxf(0.0, elapsed - 0.18) * 5.2))
				target["hips_y"] = arc * 0.52
				target["squash_y"] = 1.0 + (arc - 0.3) * 0.18
				target["arm_l"] = Vector3(-2.1, 0.0, 0.35)
				target["arm_r"] = Vector3(-2.1, 0.0, -0.35)
		"turn", "slow_turn", "look_around", "look_behind":
			var rate := 1.6 if anim == "slow_turn" else 4.0
			target["torso_yaw"] = sin(elapsed * rate) * 0.65
			target["head_yaw"] = sin(elapsed * rate + 0.25) * 0.55
		"double_take":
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
		"sit", "interact_furniture", "drive_vehicle":
			target["hips_y"] = -0.32
			target["leg_l"] = Vector3(-1.42, 0.0, 0.0)
			target["calf_l"] = Vector3(1.38, 0.0, 0.0)
			target["leg_r"] = Vector3(-1.42, 0.0, 0.0)
			target["calf_r"] = Vector3(1.38, 0.0, 0.0)
			target["arm_l"] = Vector3(-0.75, 0.0, 0.08) if anim == "drive_vehicle" else Vector3(-0.45, 0.0, 0.08)
			target["forearm_l"] = Vector3(-0.55, 0.0, 0.0)
			target["arm_r"] = Vector3(-0.75, 0.0, -0.08) if anim == "drive_vehicle" else Vector3(-0.45, 0.0, -0.08)
			target["forearm_r"] = Vector3(-0.55, 0.0, 0.0)
		"lie_down":
			target["hips_y"] = -0.45
			target["hips_pitch"] = -1.45
		"stand":
			target["hips_y"] = 0.03
		"crawl", "climb":
			target["hips_y"] = -0.46 if anim == "crawl" else 0.15
			target["torso_pitch"] = -1.1 if anim == "crawl" else -0.2
			target["head_pitch"] = 0.65
			target["arm_l"] = Vector3(-0.9 + s * 0.4, 0.0, 0.15)
			target["arm_r"] = Vector3(-0.9 - s * 0.4, 0.0, -0.15)
		"fall", "trip", "dramatic_collapse":
			target["hips_y"] = -0.38
			target["hips_pitch"] = -0.85
			target["squash_y"] = 0.88
			target["arm_l"] = Vector3(-1.6 + fast * 0.3, 0.0, 0.6)
			target["arm_r"] = Vector3(-1.6 - fast * 0.3, 0.0, -0.6)
			target["leg_l"] = Vector3(0.5, 0.0, 0.0)
			target["leg_r"] = Vector3(-0.4, 0.0, 0.0)
		"dance", "celebration", "victory_dance", "victory_pose":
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
		"ragdoll", "knockback":
			target["arm_l"] = Vector3(fast * 1.4, 0.0, 0.9)
			target["arm_r"] = Vector3(-fast * 1.4, 0.0, -0.9)
			target["leg_l"] = Vector3(fast * 1.2, 0.0, 0.3)
			target["leg_r"] = Vector3(-fast * 1.2, 0.0, -0.3)
		"teleport":
			target["hips_y"] = sin(t * 25.0) * 0.05
			target["torso_yaw"] = sin(t * 30.0) * 0.15
			target["squash_y"] = 1.15
		"laugh", "dramatic_entrance":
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
		"panic", "fear", "tantrum":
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
		"sarcastic_reaction", "stare_disbelief", "awkward_stare":
			target["torso_roll"] = 0.06
			target["head_roll"] = -0.16
			target["arm_l"] = Vector3(-0.42, 0.25, 0.28)
			target["forearm_l"] = Vector3(-1.25, 0.0, -0.35)
			target["arm_r"] = Vector3(-0.42, -0.25, -0.28)
			target["forearm_r"] = Vector3(-1.25, 0.0, 0.35)
		"point", "press_button":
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
		"open_door", "close_door", "push_object", "carry_box":
			target["torso_pitch"] = -0.18
			target["arm_l"] = Vector3(-1.15, 0.0, 0.1)
			target["arm_r"] = Vector3(-1.15, 0.0, -0.1)
		"shake_hands", "give_object":
			target["arm_r"] = Vector3(-1.05 + sin(t * 8.0) * 0.15, 0.0, -0.05)
			target["forearm_r"] = Vector3(-0.35, 0.0, 0.0)
		"hug":
			target["arm_l"] = Vector3(-1.25, -0.42, 0.15)
			target["forearm_l"] = Vector3(-0.55, 0.0, 0.0)
			target["arm_r"] = Vector3(-1.25, 0.42, -0.15)
			target["forearm_r"] = Vector3(-0.55, 0.0, 0.0)
		"use_phone", "read_book", "hold_microphone", "hold_object":
			target["head_pitch"] = -0.28 if anim in ["use_phone", "read_book"] else 0.0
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

	if is_speaking and anim in ["idle", "sit", "stand"]:
		target["arm_l"] = Vector3(-0.45 + sin(t * 6.8) * 0.18, 0.1, 0.18)
		target["forearm_l"] = Vector3(-0.85 + cos(t * 6.8) * 0.2, 0.0, 0.0)
		target["arm_r"] = Vector3(-0.55 - sin(t * 6.2) * 0.22, -0.1, -0.18)
		target["forearm_r"] = Vector3(-0.95 - cos(t * 6.2) * 0.22, 0.0, 0.0)
		target["head_pitch"] += sin(t * 8.0) * 0.07

	var thigh_len := 0.32
	var calf_len := 0.41
	var leg_l_ang := absf((target["leg_l"] as Vector3).x)
	var leg_r_ang := absf((target["leg_r"] as Vector3).x)
	var max_reach_drop := (thigh_len + calf_len) - maxf(
		thigh_len * cos(leg_l_ang) + calf_len * cos((target["calf_l"] as Vector3).x - leg_l_ang),
		thigh_len * cos(leg_r_ang) + calf_len * cos((target["calf_r"] as Vector3).x - leg_r_ang)
	)
	if not anim in ["jump", "crawl", "fall", "trip", "sit", "lie_down", "ragdoll", "knockback", "levitation", "transformation", "superpower_activation", "drive_vehicle"]:
		target["hips_y"] = clampf(float(target["hips_y"]) - maxf(0.0, max_reach_drop) * 0.55, -0.25, 0.20)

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
	has_look_target: bool,
	is_shadow: bool = false,
	use_glow_eyes: bool = false
) -> void:
	var blink_phase := fmod(t + float(seed_offset) * 0.7, 3.4)
	var blinking := blink_phase > 3.24 and not is_shadow and not expr in ["shock", "shocked", "wide_eyed", "panic", "angry"]

	var eye_tex := "bright"
	var brow_tex := "neutral"
	var mouth_tex := "neutral"
	var fx_tex := "none"
	var brow_y := 0.155
	var brow_tilt := 0.0

	match expr:
		"happy", "smile":
			eye_tex = "happy" if expr == "happy" else "bright"
			brow_tex = "raised"
			mouth_tex = "happy"
			brow_y = 0.168
		"laughing":
			eye_tex = "happy"
			brow_tex = "raised"
			mouth_tex = "laughing"
		"angry", "determined":
			eye_tex = "angry"
			brow_tex = "furrowed"
			mouth_tex = "angry" if expr == "angry" else "suspicious"
			brow_y = 0.138
		"shock", "shocked", "wide_eyed", "panic":
			eye_tex = "wide"
			brow_tex = "shocked"
			mouth_tex = "shocked"
			brow_y = 0.185
		"scared":
			eye_tex = "wide"
			brow_tex = "worried"
			mouth_tex = "scared"
			fx_tex = "sweatdrop"
		"confused", "skeptical":
			eye_tex = "squint"
			brow_tex = "skeptical"
			mouth_tex = "confused"
			brow_tilt = 0.06
		"embarrassed":
			eye_tex = "bright"
			brow_tex = "worried"
			mouth_tex = "embarrassed"
			fx_tex = "blush"
		"sad", "frown":
			eye_tex = "neutral"
			brow_tex = "worried"
			mouth_tex = "sad"
		"crying":
			eye_tex = "wince"
			brow_tex = "worried"
			mouth_tex = "crying"
			fx_tex = "tears"
		"suspicious", "sarcastic", "smug":
			eye_tex = "squint"
			brow_tex = "skeptical"
			mouth_tex = "smug" if expr == "smug" else "suspicious"
		"exhausted":
			eye_tex = "exhausted"
			brow_tex = "worried"
			mouth_tex = "exhausted"
			fx_tex = "gloom"
		"blank":
			eye_tex = "blank"
			brow_tex = "none"
			mouth_tex = "blank"
		"exaggerated_comedy":
			eye_tex = "stars" if sin(t * 6.0) > 0.0 else "wide"
			brow_tex = "shocked"
			mouth_tex = "exaggerated_comedy"
		"shadow_grin":
			is_shadow = true

	if blinking:
		eye_tex = "blink"

	# Strict speech-only mouth animation (never animate during external narration!)
	if is_speaking and not is_external_narration and lip_amp > 0.05:
		match viseme:
			"AA":
				mouth_tex = "viseme_AA"
			"EE":
				mouth_tex = "viseme_EE"
			"OO":
				mouth_tex = "viseme_OO"
			"FV":
				mouth_tex = "viseme_FV"
			"L":
				mouth_tex = "viseme_L"
			"M":
				mouth_tex = "viseme_M"
			_:
				mouth_tex = "viseme_AA" if lip_amp > 0.45 else "viseme_EE"

	if is_shadow:
		eye_tex = "glow_white"
		brow_tex = "none"
		mouth_tex = "shadow_grin"
		fx_tex = "none"
		eyes_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mouth_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	elif use_glow_eyes:
		eye_tex = "glow_white"
		eyes_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mouth_mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
	else:
		eyes_mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
		mouth_mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL

	eyes_mat.albedo_texture = TexLoader.load_tex("faces/eyes_%s.png" % eye_tex)
	brows_mat.albedo_texture = TexLoader.load_tex("faces/brows_%s.png" % brow_tex)
	mouth_mat.albedo_texture = TexLoader.load_tex("faces/mouth_%s.png" % mouth_tex)
	fx_mat.albedo_texture = TexLoader.load_tex("faces/fx_%s.png" % fx_tex)

	brows_quad.visible = brow_tex != "none"
	fx_quad.visible = fx_tex != "none"

	var gaze_offset := Vector2.ZERO
	if has_look_target:
		var local_target := face_rig.to_local(look_target)
		gaze_offset.x = clampf(local_target.x * 0.018, -0.020, 0.020)
		gaze_offset.y = clampf(local_target.y * 0.012, -0.012, 0.012)
	eyes_quad.position = Vector3(gaze_offset.x, 0.055 + gaze_offset.y, -0.005)
	brows_quad.position = Vector3(gaze_offset.x * 0.5, brow_y + gaze_offset.y * 0.5, -0.007)
	brows_quad.rotation = Vector3(0.0, deg_to_rad(180.0), brow_tilt)


func _update_hand_prop(prop_key: String) -> void:
	if prop_key == _last_prop_key:
		return
	_last_prop_key = prop_key
	for child in hand_prop_anchor.get_children():
		child.queue_free()

	match prop_key:
		"use_phone", "phone":
			_add_beveled(hand_prop_anchor, Vector3(0.11, 0.20, 0.022), Vector3.ZERO, _make_mat("#0F172A", 0.22, 0.3, Color.html("#38BDF8"), 0.85), Vector3.ZERO, 0.008, "skip")
		"hold_microphone", "microphone", "stage_performance":
			_add_beveled(hand_prop_anchor, Vector3(0.04, 0.20, 0.04), Vector3.ZERO, _make_mat("#334155", 0.4, 0.6), Vector3(15, 0, 0), 0.01, "skip")
			_add_beveled(hand_prop_anchor, Vector3(0.09, 0.09, 0.09), Vector3(0.0, 0.13, -0.02), _make_mat("#94A3B8", 0.3, 0.8), Vector3.ZERO, 0.035, "skip")
		"wifi_router":
			_add_beveled(hand_prop_anchor, Vector3(0.28, 0.08, 0.18), Vector3(-0.08, 0.0, -0.04), _make_mat("#1E293B", 0.35, 0.2), Vector3.ZERO, 0.015, "skip")
			_add_beveled(hand_prop_anchor, Vector3(0.025, 0.18, 0.025), Vector3(-0.16, 0.11, 0.0), _make_mat("#22D3EE", 0.2, 0.1, Color.html("#22D3EE"), 1.8), Vector3.ZERO, 0.005, "skip")
			_add_beveled(hand_prop_anchor, Vector3(0.025, 0.18, 0.025), Vector3(0.0, 0.11, 0.0), _make_mat("#22D3EE", 0.2, 0.1, Color.html("#22D3EE"), 1.8), Vector3.ZERO, 0.005, "skip")
		"glow_card":
			_add_beveled(hand_prop_anchor, Vector3(0.24, 0.26, 0.025), Vector3(-0.05, 0.06, -0.04), _make_mat("#FEF08A", 0.2, 0.0, Color.html("#FACC15"), 2.2), Vector3(0, 12, -12), 0.01, "skip")
		"read_book", "book", "homework_paper", "notebook":
			_add_beveled(hand_prop_anchor, Vector3(0.24, 0.04, 0.30), Vector3(-0.06, 0.0, -0.06), _make_mat("#F8FAFC", 0.72), Vector3(15, 0, 0), 0.01, "skip")
		"write":
			_add_beveled(hand_prop_anchor, Vector3(0.032, 0.25, 0.032), Vector3(0.0, 0.04, 0.0), _make_mat("#FACC15", 0.45), Vector3(35, 0, 0), 0.008, "skip")
		"eat_food", "sandwich":
			_add_beveled(hand_prop_anchor, Vector3(0.17, 0.11, 0.17), Vector3.ZERO, _make_mat("#F97316", 0.55), Vector3.ZERO, 0.025, "skip")
		"pick_up_object", "carry_box", "cardboard_box":
			_add_beveled(hand_prop_anchor, Vector3(0.32, 0.26, 0.28), Vector3(-0.14, 0.02, -0.08), _make_mat("#D97706", 0.68), Vector3.ZERO, 0.03, "skip")
		"trophy":
			_add_beveled(hand_prop_anchor, Vector3(0.14, 0.24, 0.14), Vector3(0.0, 0.08, 0.0), _make_mat("#FACC15", 0.2, 0.85), Vector3.ZERO, 0.03, "skip")
		"flashlight":
			_add_beveled(hand_prop_anchor, Vector3(0.07, 0.07, 0.28), Vector3(0.0, 0.0, -0.08), _make_mat("#1E293B", 0.35, 0.6), Vector3.ZERO, 0.015, "skip")


func _update_glitch_aura(t: float) -> void:
	if glitch_cubes.is_empty():
		return
	for i in range(glitch_cubes.size()):
		var ang := t * 2.8 + float(i) * (TAU / float(glitch_cubes.size()))
		glitch_cubes[i].position = Vector3(cos(ang) * 0.58, 0.45 + sin(t * 4.0 + i) * 0.25, sin(ang) * 0.58)
		glitch_cubes[i].rotation = Vector3(t * 1.5, t * 2.1, float(i))
