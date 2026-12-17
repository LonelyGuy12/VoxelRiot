class_name BlockCharacter
extends Node3D

## Original procedural blocky cartoon character rig with Skeleton3D,
## AnimationPlayer ambient loops, articulated FaceRig, 40 animations, and ragdoll physics.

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
var arm_r_idx: int = 4
var leg_l_idx: int = 5
var leg_r_idx: int = 6

var root_visual: Node3D
var head_mount: Node3D
var face_rig: Node3D
var eye_l_pupil: MeshInstance3D
var eye_r_pupil: MeshInstance3D
var lid_l: MeshInstance3D
var lid_r: MeshInstance3D
var brow_l: MeshInstance3D
var brow_r: MeshInstance3D
var mouth_group: Node3D
var mouth_cavity: MeshInstance3D
var mouth_teeth: MeshInstance3D
var tear_l: MeshInstance3D
var tear_r: MeshInstance3D
var blush_l: MeshInstance3D
var blush_r: MeshInstance3D
var hand_prop_anchor: Node3D
var glitch_cubes: Array[MeshInstance3D] = []

var current_anim: String = "idle"
var current_expr: String = "neutral"
var current_lip_amp: float = 0.0
var is_speaking: bool = false
var current_pos: Vector3 = Vector3.ZERO
var current_yaw: float = 0.0

# Smooth bone pose state for blending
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
	"arm_r": Vector3.ZERO,
	"leg_l": Vector3.ZERO,
	"leg_r": Vector3.ZERO,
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
		scale = Vector3(float(scale_arr[0]), float(scale_arr[1]), float(scale_arr[2]))

	_build_skeleton_and_meshes()
	_build_animation_player()


func _make_mat(hex_color: String, roughness: float = 0.65, metallic: float = 0.04, emission: Color = Color.BLACK, emission_energy: float = 0.0) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color.html(hex_color)
	mat.roughness = roughness
	mat.metallic = metallic
	if emission_energy > 0.0:
		mat.emission_enabled = true
		mat.emission = emission
		mat.emission_energy_multiplier = emission_energy
	return mat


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


func _build_skeleton_and_meshes() -> void:
	root_visual = Node3D.new()
	root_visual.name = "VisualRoot"
	add_child(root_visual)

	skeleton = Skeleton3D.new()
	skeleton.name = "BlockSkeleton"
	root_visual.add_child(skeleton)

	# Bone hierarchy (face points toward -Z so Godot look_at aims face naturally)
	hips_idx = skeleton.add_bone("hips")
	skeleton.set_bone_rest(hips_idx, Transform3D(Basis(), Vector3(0.0, 0.74, 0.0)))

	torso_idx = skeleton.add_bone("torso")
	skeleton.set_bone_parent(torso_idx, hips_idx)
	skeleton.set_bone_rest(torso_idx, Transform3D(Basis(), Vector3(0.0, 0.02, 0.0)))

	head_idx = skeleton.add_bone("head")
	skeleton.set_bone_parent(head_idx, torso_idx)
	skeleton.set_bone_rest(head_idx, Transform3D(Basis(), Vector3(0.0, 0.72, 0.0)))

	arm_l_idx = skeleton.add_bone("arm_l")
	skeleton.set_bone_parent(arm_l_idx, torso_idx)
	skeleton.set_bone_rest(arm_l_idx, Transform3D(Basis(), Vector3(-0.44, 0.62, 0.0)))

	arm_r_idx = skeleton.add_bone("arm_r")
	skeleton.set_bone_parent(arm_r_idx, torso_idx)
	skeleton.set_bone_rest(arm_r_idx, Transform3D(Basis(), Vector3(0.44, 0.62, 0.0)))

	leg_l_idx = skeleton.add_bone("leg_l")
	skeleton.set_bone_parent(leg_l_idx, hips_idx)
	skeleton.set_bone_rest(leg_l_idx, Transform3D(Basis(), Vector3(-0.16, 0.0, 0.0)))

	leg_r_idx = skeleton.add_bone("leg_r")
	skeleton.set_bone_parent(leg_r_idx, hips_idx)
	skeleton.set_bone_rest(leg_r_idx, Transform3D(Basis(), Vector3(0.16, 0.0, 0.0)))

	# Copy all bone rest transforms into active poses so every BoneAttachment3D sits accurately!
	skeleton.reset_bone_poses()

	var skin_mat := _make_mat(str(appearance.get("skin_color", "#F3C69F")), 0.62)
	var torso_mat := _make_mat(str(appearance.get("torso_color", "#2563EB")), 0.6)
	var leg_mat := _make_mat(str(appearance.get("leg_color", "#1E3A8A")), 0.65)
	var accent_mat := _make_mat(str(appearance.get("accent_color", "#60A5FA")), 0.45)
	var hair_mat := _make_mat(str(appearance.get("hair_color", "#5C3A21")), 0.7)
	var shoe_mat := _make_mat("#1E293B", 0.55)
	var accessories: Array = appearance.get("accessories", [])

	# Torso attachment
	var torso_att := _attach_bone("torso")
	_add_box(torso_att, Vector3(0.60, 0.68, 0.34), Vector3(0.0, 0.34, 0.0), torso_mat)
	# Subtle shirt collar
	_add_box(torso_att, Vector3(0.32, 0.06, 0.36), Vector3(0.0, 0.66, 0.0), _make_mat("#F8FAFC", 0.6))
	if accessories.has("red_tie"):
		_add_box(torso_att, Vector3(0.10, 0.38, 0.04), Vector3(0.0, 0.42, -0.185), _make_mat("#DC2626", 0.45))
	if accessories.has("backpack_strap"):
		_add_box(torso_att, Vector3(0.48, 0.52, 0.22), Vector3(0.0, 0.32, 0.26), _make_mat("#B45309", 0.7))
		_add_box(torso_att, Vector3(0.07, 0.66, 0.38), Vector3(-0.18, 0.35, 0.0), _make_mat("#92400E", 0.7))
		_add_box(torso_att, Vector3(0.07, 0.66, 0.38), Vector3(0.18, 0.35, 0.0), _make_mat("#92400E", 0.7))

	# Left & Right Arms
	var arm_l_att := _attach_bone("arm_l")
	_add_box(arm_l_att, Vector3(0.22, 0.46, 0.24), Vector3(0.0, -0.23, 0.0), torso_mat)
	_add_box(arm_l_att, Vector3(0.20, 0.20, 0.22), Vector3(0.0, -0.56, 0.0), skin_mat)

	var arm_r_att := _attach_bone("arm_r")
	_add_box(arm_r_att, Vector3(0.22, 0.46, 0.24), Vector3(0.0, -0.23, 0.0), torso_mat)
	_add_box(arm_r_att, Vector3(0.20, 0.20, 0.22), Vector3(0.0, -0.56, 0.0), skin_mat)
	hand_prop_anchor = Node3D.new()
	hand_prop_anchor.position = Vector3(0.0, -0.62, -0.14)
	arm_r_att.add_child(hand_prop_anchor)

	# Left & Right Legs
	var shoe_accent := _make_mat("#DC2626", 0.5) if accessories.has("red_sneakers") else shoe_mat
	var leg_l_att := _attach_bone("leg_l")
	_add_box(leg_l_att, Vector3(0.26, 0.60, 0.28), Vector3(0.0, -0.32, 0.0), leg_mat)
	_add_box(leg_l_att, Vector3(0.28, 0.14, 0.34), Vector3(0.0, -0.67, -0.03), shoe_accent)

	var leg_r_att := _attach_bone("leg_r")
	_add_box(leg_r_att, Vector3(0.26, 0.60, 0.28), Vector3(0.0, -0.32, 0.0), leg_mat)
	_add_box(leg_r_att, Vector3(0.28, 0.14, 0.34), Vector3(0.0, -0.67, -0.03), shoe_accent)

	# Head + Hair + Accessories + FaceRig
	head_mount = _attach_bone("head")
	_add_box(head_mount, Vector3(0.56, 0.54, 0.52), Vector3(0.0, 0.27, 0.0), skin_mat)
	_build_hair(head_mount, str(appearance.get("hair_style", "messy_tuft")), hair_mat, accent_mat, accessories)
	_build_face_rig(head_mount, skin_mat, accessories)

	if bool(appearance.get("glitch_fx", false)):
		_build_glitch_aura(torso_att, accent_mat)


func _attach_bone(bone_name: String) -> BoneAttachment3D:
	var att := BoneAttachment3D.new()
	att.name = "Attach_" + bone_name
	att.bone_name = bone_name
	skeleton.add_child(att)
	return att


func _build_hair(parent: Node3D, style: String, hair_mat: Material, accent_mat: Material, accessories: Array) -> void:
	match style:
		"messy_tuft":
			_add_box(parent, Vector3(0.60, 0.14, 0.56), Vector3(0.0, 0.55, 0.0), hair_mat)
			_add_box(parent, Vector3(0.20, 0.14, 0.22), Vector3(-0.12, 0.63, -0.08), hair_mat, Vector3(10, 0, 14))
			_add_box(parent, Vector3(0.18, 0.12, 0.20), Vector3(0.14, 0.62, 0.05), hair_mat, Vector3(-8, 0, -16))
		"spiky_crop":
			_add_box(parent, Vector3(0.58, 0.11, 0.54), Vector3(0.0, 0.54, 0.0), hair_mat)
			for i in range(-1, 2):
				_add_box(parent, Vector3(0.14, 0.14, 0.16), Vector3(i * 0.16, 0.62, -0.04), hair_mat, Vector3(-12, 0, i * -10))
		"sleek_bob":
			_add_box(parent, Vector3(0.62, 0.14, 0.58), Vector3(0.0, 0.55, 0.02), hair_mat)
			_add_box(parent, Vector3(0.10, 0.44, 0.50), Vector3(-0.31, 0.32, 0.04), hair_mat)
			_add_box(parent, Vector3(0.10, 0.44, 0.50), Vector3(0.31, 0.32, 0.04), hair_mat)
			_add_box(parent, Vector3(0.62, 0.46, 0.12), Vector3(0.0, 0.32, 0.26), hair_mat)
		"flat_top_gray":
			_add_box(parent, Vector3(0.60, 0.13, 0.55), Vector3(0.0, 0.54, 0.01), hair_mat)
			_add_box(parent, Vector3(0.10, 0.22, 0.42), Vector3(-0.29, 0.41, 0.08), hair_mat)
			_add_box(parent, Vector3(0.10, 0.22, 0.42), Vector3(0.29, 0.41, 0.08), hair_mat)
		"voxel_crown":
			var glow_mat := _make_mat("#22D3EE", 0.3, 0.1, Color.html("#22D3EE"), 1.6)
			_add_box(parent, Vector3(0.58, 0.10, 0.54), Vector3(0.0, 0.55, 0.0), hair_mat)
			_add_box(parent, Vector3(0.12, 0.16, 0.12), Vector3(-0.18, 0.66, -0.10), glow_mat)
			_add_box(parent, Vector3(0.14, 0.20, 0.14), Vector3(0.0, 0.68, 0.0), accent_mat)
			_add_box(parent, Vector3(0.12, 0.16, 0.12), Vector3(0.18, 0.66, 0.10), glow_mat)

	if accessories.has("backward_cap"):
		var cap_mat := _make_mat("#15803D", 0.55)
		_add_box(parent, Vector3(0.61, 0.14, 0.56), Vector3(0.0, 0.58, 0.02), cap_mat)
		_add_box(parent, Vector3(0.42, 0.04, 0.26), Vector3(0.0, 0.54, 0.36), _make_mat("#14532D", 0.55))


func _build_face_rig(parent: Node3D, skin_mat: Material, accessories: Array) -> void:
	face_rig = Node3D.new()
	face_rig.name = "FaceRig"
	face_rig.position = Vector3(0.0, 0.27, -0.266)
	parent.add_child(face_rig)

	var white_mat := _make_mat("#FFFFFF", 0.25)
	var dark_mat := _make_mat("#0F172A", 0.2)
	var brow_mat := _make_mat(str(appearance.get("hair_color", "#1E293B")), 0.7)
	var mouth_dark := _make_mat("#450A0A", 0.5)
	var teeth_mat := _make_mat("#F8FAFC", 0.3)

	# Eyes
	_add_box(face_rig, Vector3(0.12, 0.12, 0.02), Vector3(-0.13, 0.04, 0.0), white_mat)
	_add_box(face_rig, Vector3(0.12, 0.12, 0.02), Vector3(0.13, 0.04, 0.0), white_mat)

	eye_l_pupil = _add_box(face_rig, Vector3(0.06, 0.07, 0.025), Vector3(-0.13, 0.04, -0.008), dark_mat)
	eye_r_pupil = _add_box(face_rig, Vector3(0.06, 0.07, 0.025), Vector3(0.13, 0.04, -0.008), dark_mat)

	lid_l = _add_box(face_rig, Vector3(0.13, 0.13, 0.03), Vector3(-0.13, 0.10, -0.012), skin_mat)
	lid_l.scale.y = 0.05
	lid_r = _add_box(face_rig, Vector3(0.13, 0.13, 0.03), Vector3(0.13, 0.10, -0.012), skin_mat)
	lid_r.scale.y = 0.05

	# Eyebrows
	brow_l = _add_box(face_rig, Vector3(0.14, 0.035, 0.03), Vector3(-0.13, 0.14, -0.012), brow_mat)
	brow_r = _add_box(face_rig, Vector3(0.14, 0.035, 0.03), Vector3(0.13, 0.14, -0.012), brow_mat)

	# Optional glasses or mustache or neon visor
	if accessories.has("round_glasses"):
		var frame_mat := _make_mat("#1E1B4B", 0.3, 0.3)
		_add_box(face_rig, Vector3(0.16, 0.02, 0.035), Vector3(-0.13, 0.105, -0.015), frame_mat)
		_add_box(face_rig, Vector3(0.16, 0.02, 0.035), Vector3(-0.13, -0.025, -0.015), frame_mat)
		_add_box(face_rig, Vector3(0.16, 0.02, 0.035), Vector3(0.13, 0.105, -0.015), frame_mat)
		_add_box(face_rig, Vector3(0.16, 0.02, 0.035), Vector3(0.13, -0.025, -0.015), frame_mat)
		_add_box(face_rig, Vector3(0.08, 0.02, 0.035), Vector3(0.0, 0.05, -0.015), frame_mat)

	if accessories.has("mustache"):
		_add_box(face_rig, Vector3(0.24, 0.045, 0.035), Vector3(0.0, -0.06, -0.016), brow_mat)

	if accessories.has("neon_visor"):
		var visor_mat := _make_mat("#06B6D4", 0.1, 0.2, Color.html("#22D3EE"), 1.2)
		visor_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		visor_mat.albedo_color.a = 0.45
		_add_box(face_rig, Vector3(0.46, 0.13, 0.03), Vector3(0.0, 0.04, -0.022), visor_mat)

	# Mouth rig
	mouth_group = Node3D.new()
	mouth_group.position = Vector3(0.0, -0.14, -0.005)
	face_rig.add_child(mouth_group)

	mouth_cavity = _add_box(mouth_group, Vector3(0.18, 0.09, 0.025), Vector3.ZERO, mouth_dark)
	mouth_teeth = _add_box(mouth_group, Vector3(0.15, 0.025, 0.028), Vector3(0.0, 0.028, -0.003), teeth_mat)

	# Emotional accents: tears & blush
	var tear_mat := _make_mat("#38BDF8", 0.2, 0.0, Color.html("#38BDF8"), 0.4)
	tear_l = _add_box(face_rig, Vector3(0.04, 0.14, 0.02), Vector3(-0.14, -0.06, -0.014), tear_mat)
	tear_r = _add_box(face_rig, Vector3(0.04, 0.14, 0.02), Vector3(0.14, -0.06, -0.014), tear_mat)
	tear_l.visible = false
	tear_r.visible = false

	var blush_mat := _make_mat("#FB7185", 0.7)
	blush_l = _add_box(face_rig, Vector3(0.09, 0.04, 0.015), Vector3(-0.19, -0.06, -0.008), blush_mat)
	blush_r = _add_box(face_rig, Vector3(0.09, 0.04, 0.015), Vector3(0.19, -0.06, -0.008), blush_mat)
	blush_l.visible = false
	blush_r.visible = false


func _build_glitch_aura(parent: Node3D, accent_mat: Material) -> void:
	var neon := _make_mat("#22D3EE", 0.2, 0.2, Color.html("#22D3EE"), 2.0)
	for i in range(4):
		var c := _add_box(parent, Vector3(0.08, 0.08, 0.08), Vector3(0.0, 0.5, 0.0), neon if i % 2 == 0 else accent_mat)
		glitch_cubes.append(c)


func _build_animation_player() -> void:
	anim_player = AnimationPlayer.new()
	anim_player.name = "CharacterAnimPlayer"
	add_child(anim_player)
	# Register lightweight AnimationLibrary for reusable clip metadata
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
	has_look_target: bool
) -> void:
	current_anim = anim_name
	current_expr = expr_name
	is_speaking = speaking
	current_lip_amp = clampf(lip_amp if speaking else 0.0, 0.0, 1.0)

	# Update world position cleanly for movement animations
	if anim_name in ["walk", "run", "sprint", "crawl", "teleport"]:
		var move_speed := 0.22 if anim_name == "walk" else 0.45
		if anim_name == "teleport":
			current_pos = target_pos
		else:
			current_pos = current_pos.lerp(target_pos, move_speed)
	elif anim_name != "ragdoll":
		current_pos = current_pos.lerp(target_pos, 0.18)

	# Smoothly turn character toward look_target
	if has_look_target and anim_name != "ragdoll":
		var dir := look_target - current_pos
		dir.y = 0.0
		if dir.length() > 0.05:
			# Character face points toward -Z locally, so atan2(-x, -z) aligns -Z to dir
			var desired_yaw := atan2(-dir.x, -dir.z)
			current_yaw = lerp_angle(current_yaw, desired_yaw, 0.22)

	# Ragdoll physics reaction
	if anim_name == "ragdoll":
		if not ragdoll_active:
			ragdoll_active = true
			ragdoll_vel = Vector3(sin(float(seed_offset) + t) * 2.2, 4.2, 1.8)
			ragdoll_ang = Vector3(7.5, 4.2, 6.1)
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

	_apply_body_animation(t, anim_name)
	_apply_facial_expression(t, expr_name, current_lip_amp)
	_update_hand_prop(anim_name)
	_update_glitch_aura(t)


func _apply_body_animation(t: float, anim: String) -> void:
	var target := {
		"hips_y": 0.0,
		"hips_pitch": 0.0,
		"hips_roll": 0.0,
		"torso_pitch": 0.0,
		"torso_yaw": 0.0,
		"torso_roll": 0.0,
		"head_pitch": 0.0,
		"head_yaw": 0.0,
		"head_roll": 0.0,
		"arm_l": Vector3(0.0, 0.0, 0.06),
		"arm_r": Vector3(0.0, 0.0, -0.06),
		"leg_l": Vector3.ZERO,
		"leg_r": Vector3.ZERO,
	}

	var s := sin(t * 6.0 + float(seed_offset))
	var f := sin(t * 12.0 + float(seed_offset))
	var fast := sin(t * 18.0)

	match anim:
		"idle":
			target["hips_y"] = sin(t * 2.5 + seed_offset) * 0.015
			target["arm_l"] = Vector3(sin(t * 2.5) * 0.04, 0.0, 0.07)
			target["arm_r"] = Vector3(-sin(t * 2.5) * 0.04, 0.0, -0.07)
		"walk":
			var w := sin(t * 7.5)
			target["hips_y"] = absf(w) * 0.04
			target["leg_l"] = Vector3(w * 0.55, 0.0, 0.0)
			target["leg_r"] = Vector3(-w * 0.55, 0.0, 0.0)
			target["arm_l"] = Vector3(-w * 0.45, 0.0, 0.08)
			target["arm_r"] = Vector3(w * 0.45, 0.0, -0.08)
		"run", "sprint":
			var spd := 12.5 if anim == "run" else 16.0
			var r := sin(t * spd)
			target["hips_y"] = absf(r) * 0.09
			target["torso_pitch"] = -0.22
			target["leg_l"] = Vector3(r * 0.95, 0.0, 0.0)
			target["leg_r"] = Vector3(-r * 0.95, 0.0, 0.0)
			target["arm_l"] = Vector3(-r * 0.9, 0.0, 0.12)
			target["arm_r"] = Vector3(r * 0.9, 0.0, -0.12)
		"jump":
			target["hips_y"] = absf(sin(t * 5.0)) * 0.48
			target["arm_l"] = Vector3(-2.1, 0.0, 0.35)
			target["arm_r"] = Vector3(-2.1, 0.0, -0.35)
			target["leg_l"] = Vector3(0.3, 0.0, 0.0)
			target["leg_r"] = Vector3(-0.2, 0.0, 0.0)
		"turn":
			target["torso_yaw"] = sin(t * 4.0) * 0.55
			target["head_yaw"] = sin(t * 4.0) * 0.45
		"sit", "interact_furniture":
			target["hips_y"] = -0.32
			target["leg_l"] = Vector3(-1.35, 0.0, 0.0)
			target["leg_r"] = Vector3(-1.35, 0.0, 0.0)
			target["arm_l"] = Vector3(-0.45, 0.0, 0.05)
			target["arm_r"] = Vector3(-0.45, 0.0, -0.05)
		"stand":
			target["hips_y"] = 0.03
		"crawl":
			target["hips_y"] = -0.45
			target["torso_pitch"] = -1.1
			target["head_pitch"] = 0.65
			target["arm_l"] = Vector3(-0.9 + s * 0.4, 0.0, 0.15)
			target["arm_r"] = Vector3(-0.9 - s * 0.4, 0.0, -0.15)
		"fall", "trip":
			target["hips_y"] = -0.38
			target["hips_pitch"] = -0.85
			target["arm_l"] = Vector3(-1.6 + fast * 0.3, 0.0, 0.6)
			target["arm_r"] = Vector3(-1.6 - fast * 0.3, 0.0, -0.6)
			target["leg_l"] = Vector3(0.5, 0.0, 0.0)
			target["leg_r"] = Vector3(-0.4, 0.0, 0.0)
		"dance", "celebration":
			target["hips_y"] = absf(sin(t * 8.0)) * 0.14
			target["torso_roll"] = sin(t * 4.0) * 0.18
			target["arm_l"] = Vector3(-2.3 + sin(t * 8.0) * 0.35, 0.0, 0.45)
			target["arm_r"] = Vector3(-2.3 - sin(t * 8.0) * 0.35, 0.0, -0.45)
			target["leg_l"] = Vector3(sin(t * 8.0) * 0.3, 0.0, 0.0)
			target["leg_r"] = Vector3(-sin(t * 8.0) * 0.3, 0.0, 0.0)
		"ragdoll":
			target["arm_l"] = Vector3(fast * 1.4, 0.0, 0.9)
			target["arm_r"] = Vector3(-fast * 1.4, 0.0, -0.9)
			target["leg_l"] = Vector3(fast * 1.2, 0.0, 0.3)
			target["leg_r"] = Vector3(-fast * 1.2, 0.0, -0.3)
		"teleport":
			target["hips_y"] = sin(t * 25.0) * 0.05
			target["torso_yaw"] = sin(t * 30.0) * 0.15
		"laugh":
			target["hips_y"] = absf(f) * 0.05
			target["torso_pitch"] = 0.25 + f * 0.12
			target["head_pitch"] = 0.25 + f * 0.15
			target["arm_l"] = Vector3(-0.7, 0.0, 0.25)
			target["arm_r"] = Vector3(-0.7, 0.0, -0.25)
		"cry":
			target["torso_pitch"] = -0.15
			target["head_pitch"] = -0.25 + sin(t * 10.0) * 0.06
			target["arm_l"] = Vector3(-1.35, 0.25, -0.35)
			target["arm_r"] = Vector3(-1.35, -0.25, 0.35)
		"panic", "fear":
			target["hips_y"] = absf(fast) * 0.06
			target["torso_roll"] = fast * 0.12
			target["head_yaw"] = fast * 0.28
			target["arm_l"] = Vector3(-2.5 + fast * 0.3, 0.0, 0.35)
			target["arm_r"] = Vector3(-2.5 - fast * 0.3, 0.0, -0.35)
		"anger", "frustration":
			target["torso_pitch"] = -0.18
			target["head_pitch"] = -0.12
			target["arm_l"] = Vector3(-0.4, 0.0, 0.35)
			target["arm_r"] = Vector3(-1.45 + s * 0.22, 0.0, -0.1)
		"shock":
			target["hips_y"] = 0.12
			target["torso_pitch"] = 0.22
			target["head_pitch"] = 0.15
			target["arm_l"] = Vector3(-1.4, 0.0, 0.65)
			target["arm_r"] = Vector3(-1.4, 0.0, -0.65)
		"confusion":
			target["head_roll"] = 0.36
			target["arm_r"] = Vector3(-1.25, 0.2, 0.2)
			target["arm_l"] = Vector3(-0.3, 0.0, 0.3)
		"embarrassment":
			target["torso_pitch"] = -0.14
			target["head_pitch"] = -0.32
			target["arm_l"] = Vector3(-1.05, 0.2, -0.25)
			target["arm_r"] = Vector3(-0.3, 0.0, -0.1)
		"facepalm":
			target["head_pitch"] = -0.22
			target["arm_r"] = Vector3(-1.75, -0.25, 0.45)
			target["arm_l"] = Vector3(-0.2, 0.0, 0.12)
		"sarcastic_reaction":
			target["torso_roll"] = 0.08
			target["head_roll"] = -0.16
			target["arm_l"] = Vector3(-0.6, 0.3, 0.35)
			target["arm_r"] = Vector3(-0.6, -0.3, -0.35)
		"point":
			target["torso_pitch"] = -0.1
			target["arm_r"] = Vector3(-1.55, 0.0, -0.05)
			target["arm_l"] = Vector3(-0.2, 0.0, 0.12)
		"wave":
			target["arm_r"] = Vector3(-2.45, 0.0, -0.45 + sin(t * 10.0) * 0.35)
		"pick_up_object", "drop_object":
			target["torso_pitch"] = -0.55
			target["arm_l"] = Vector3(-0.9, 0.0, 0.0)
			target["arm_r"] = Vector3(-0.9, 0.0, 0.0)
		"throw_object":
			target["torso_pitch"] = -0.25
			target["arm_r"] = Vector3(-1.8 + sin(t * 10.0) * 0.9, 0.0, -0.15)
		"open_door", "close_door", "push_object":
			target["torso_pitch"] = -0.22
			target["arm_l"] = Vector3(-1.25, 0.0, 0.1)
			target["arm_r"] = Vector3(-1.25, 0.0, -0.1)
		"shake_hands":
			target["arm_r"] = Vector3(-1.1 + sin(t * 8.0) * 0.15, 0.0, -0.05)
		"hug":
			target["arm_l"] = Vector3(-1.35, -0.45, 0.15)
			target["arm_r"] = Vector3(-1.35, 0.45, -0.15)
		"use_phone":
			target["head_pitch"] = -0.35
			target["arm_r"] = Vector3(-1.15, -0.2, 0.28)
		"eat_food":
			target["arm_r"] = Vector3(-1.35 + sin(t * 7.0) * 0.25, -0.15, 0.2)
		"write":
			target["torso_pitch"] = -0.2
			target["head_pitch"] = -0.3
			target["arm_r"] = Vector3(-1.0 + sin(t * 12.0) * 0.12, -0.15, 0.1)

	# Add subtle speaking gesture energy when character talks
	if is_speaking and anim == "idle":
		target["arm_l"] = Vector3(-0.45 + sin(t * 8.0) * 0.18, 0.0, 0.18)
		target["arm_r"] = Vector3(-0.55 - sin(t * 7.0) * 0.22, 0.0, -0.18)
		target["head_pitch"] += sin(t * 9.0) * 0.08

	# Smooth pose blending
	var blend := 0.28
	pose_state["hips_y"] = lerpf(float(pose_state["hips_y"]), float(target["hips_y"]), blend)
	pose_state["torso_pitch"] = lerpf(float(pose_state["torso_pitch"]), float(target["torso_pitch"]), blend)
	pose_state["torso_yaw"] = lerpf(float(pose_state["torso_yaw"]), float(target["torso_yaw"]), blend)
	pose_state["torso_roll"] = lerpf(float(pose_state["torso_roll"]), float(target["torso_roll"]), blend)
	pose_state["head_pitch"] = lerpf(float(pose_state["head_pitch"]), float(target["head_pitch"]), blend)
	pose_state["head_yaw"] = lerpf(float(pose_state["head_yaw"]), float(target["head_yaw"]), blend)
	pose_state["head_roll"] = lerpf(float(pose_state["head_roll"]), float(target["head_roll"]), blend)
	pose_state["arm_l"] = (pose_state["arm_l"] as Vector3).lerp(target["arm_l"], blend)
	pose_state["arm_r"] = (pose_state["arm_r"] as Vector3).lerp(target["arm_r"], blend)
	pose_state["leg_l"] = (pose_state["leg_l"] as Vector3).lerp(target["leg_l"], blend)
	pose_state["leg_r"] = (pose_state["leg_r"] as Vector3).lerp(target["leg_r"], blend)

	skeleton.set_bone_pose_position(hips_idx, Vector3(0.0, 0.74 + float(pose_state["hips_y"]), 0.0))
	skeleton.set_bone_pose_rotation(hips_idx, Quaternion.from_euler(Vector3(float(target["hips_pitch"]), 0.0, float(target["hips_roll"]))))
	skeleton.set_bone_pose_rotation(torso_idx, Quaternion.from_euler(Vector3(float(pose_state["torso_pitch"]), float(pose_state["torso_yaw"]), float(pose_state["torso_roll"]))))
	skeleton.set_bone_pose_rotation(head_idx, Quaternion.from_euler(Vector3(float(pose_state["head_pitch"]), float(pose_state["head_yaw"]), float(pose_state["head_roll"]))))
	skeleton.set_bone_pose_rotation(arm_l_idx, Quaternion.from_euler(pose_state["arm_l"]))
	skeleton.set_bone_pose_rotation(arm_r_idx, Quaternion.from_euler(pose_state["arm_r"]))
	skeleton.set_bone_pose_rotation(leg_l_idx, Quaternion.from_euler(pose_state["leg_l"]))
	skeleton.set_bone_pose_rotation(leg_r_idx, Quaternion.from_euler(pose_state["leg_r"]))


func _apply_facial_expression(t: float, expr: String, lip_amp: float) -> void:
	# Deterministic blink every ~3.2 seconds
	var blink_phase := fmod(t + float(seed_offset) * 0.7, 3.2)
	var blinking := blink_phase > 3.06
	var lid_scale := 1.0 if blinking else 0.05

	var brow_l_rot := 0.0
	var brow_r_rot := 0.0
	var brow_y := 0.14
	var mouth_w := 1.0
	var mouth_h := 0.28
	var pupil_scale := 1.0

	tear_l.visible = false
	tear_r.visible = false
	blush_l.visible = false
	blush_r.visible = false

	match expr:
		"smile":
			brow_y = 0.155
			mouth_w = 1.25
			mouth_h = 0.55
		"frown":
			brow_l_rot = 0.18
			brow_r_rot = -0.18
			mouth_w = 0.85
			mouth_h = 0.24
		"shock", "wide_eyed", "panic":
			brow_y = 0.19
			pupil_scale = 0.65
			mouth_w = 0.88
			mouth_h = 1.35
			lid_scale = 0.02
		"angry":
			brow_l_rot = -0.35
			brow_r_rot = 0.35
			brow_y = 0.115
			mouth_w = 1.15
			mouth_h = 0.75
		"confused":
			brow_l_rot = 0.2
			brow_r_rot = -0.22
			brow_y = 0.16
			mouth_w = 0.7
			mouth_h = 0.35
		"crying":
			brow_l_rot = 0.25
			brow_r_rot = -0.25
			mouth_w = 1.1
			mouth_h = 1.05
			tear_l.visible = true
			tear_r.visible = true
		"sarcastic", "smug":
			brow_l_rot = -0.18
			brow_r_rot = 0.12
			lid_scale = 0.42
			mouth_w = 1.1
			mouth_h = 0.35
		"embarrassed":
			brow_l_rot = 0.18
			brow_r_rot = -0.18
			blush_l.visible = true
			blush_r.visible = true
			mouth_w = 0.65
			mouth_h = 0.25

	# Only speaking character moves mouth with lip_amp!
	if is_speaking and lip_amp > 0.04:
		mouth_h = maxf(0.25, 0.25 + lip_amp * 1.35)
		mouth_w = lerpf(0.85, 1.28, sin(t * 24.0) * 0.5 + 0.5)

	lid_l.scale.y = lid_scale
	lid_r.scale.y = lid_scale
	brow_l.rotation.z = brow_l_rot
	brow_r.rotation.z = brow_r_rot
	brow_l.position.y = brow_y
	brow_r.position.y = brow_y
	eye_l_pupil.scale = Vector3(pupil_scale, pupil_scale, 1.0)
	eye_r_pupil.scale = Vector3(pupil_scale, pupil_scale, 1.0)
	mouth_group.scale = Vector3(mouth_w, mouth_h, 1.0)
	mouth_teeth.visible = mouth_h > 0.45


func _update_hand_prop(anim: String) -> void:
	if anim == _last_prop_anim:
		return
	_last_prop_anim = anim
	for child in hand_prop_anchor.get_children():
		child.queue_free()

	if anim == "use_phone":
		_add_box(hand_prop_anchor, Vector3(0.11, 0.20, 0.02), Vector3.ZERO, _make_mat("#0F172A", 0.3, 0.2, Color.html("#38BDF8"), 0.5))
	elif anim == "write":
		_add_box(hand_prop_anchor, Vector3(0.03, 0.24, 0.03), Vector3(0.0, 0.04, 0.0), _make_mat("#FACC15", 0.5), Vector3(35, 0, 0))
	elif anim == "eat_food":
		_add_box(hand_prop_anchor, Vector3(0.16, 0.10, 0.16), Vector3.ZERO, _make_mat("#F97316", 0.6))
	elif anim == "pick_up_object":
		_add_box(hand_prop_anchor, Vector3(0.24, 0.20, 0.22), Vector3(-0.1, 0.0, -0.05), _make_mat("#D97706", 0.7))


func _update_glitch_aura(t: float) -> void:
	if glitch_cubes.is_empty():
		return
	for i in range(glitch_cubes.size()):
		var ang := t * 2.8 + float(i) * (TAU / float(glitch_cubes.size()))
		glitch_cubes[i].position = Vector3(cos(ang) * 0.56, 0.45 + sin(t * 4.0 + i) * 0.25, sin(ang) * 0.56)
		glitch_cubes[i].rotation = Vector3(t * 1.5, t * 2.1, float(i))
