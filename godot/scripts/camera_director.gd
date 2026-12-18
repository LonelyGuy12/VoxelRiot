class_name CameraDirector
extends Node3D

## VoxelRiot 2.0 Director-Controlled Cinematic 9:16 Camera:
## - 22 shot types (establishing, two_shot, OTS, push_in, pull_out, orbit, crash_zoom, whip_pan, etc.)
## - Rule-of-thirds offsets, proper headroom/lead-room, selective practical DOF on close-ups
## - Cast sightline & obstacle clipping avoidance.

var camera: Camera3D
var env_builder: Node3D
var cam_attrs: CameraAttributesPractical
var aspect_ratio_mode: String = "9:16"

var current_pos: Vector3 = Vector3(0.0, 2.0, 5.2)
var current_look: Vector3 = Vector3(0.0, 1.25, -0.5)
var current_fov: float = 52.0
var current_dutch_deg: float = 0.0
var current_shot_key: String = ""


func setup(cam: Camera3D, builder: Node3D) -> void:
	camera = cam
	env_builder = builder
	camera.current = true
	camera.near = 0.1
	camera.far = 70.0
	camera.keep_aspect = Camera3D.KEEP_HEIGHT

	cam_attrs = CameraAttributesPractical.new()
	cam_attrs.dof_blur_far_enabled = false
	cam_attrs.dof_blur_far_distance = 5.5
	cam_attrs.dof_blur_far_transition = 2.5
	cam_attrs.dof_blur_amount = 0.08
	camera.attributes = cam_attrs


func update_camera(
	t: float,
	shot: Dictionary,
	characters: Dictionary,
	room_bounds: AABB
) -> void:
	var shot_type := str(shot.get("shot_type", "wide_shot"))
	var target_id := str(shot.get("target_character", ""))
	var secondary_id := str(shot.get("secondary_character", ""))
	var transition := str(shot.get("transition", "cut"))
	var shake := float(shot.get("shake_intensity", 0.0))
	var dutch_deg := float(shot.get("dutch_deg", 0.0))
	var zoom_factor := maxf(0.5, float(shot.get("zoom_factor", 1.0)))
	var dof_enabled := bool(shot.get("dof_enabled", false))
	var easing := str(shot.get("easing", "smooth"))
	var comp_off: Array = shot.get("composition_offset", [0.0, 0.0])
	var start_sec := float(shot.get("start_sec", 0.0))
	var end_sec := maxf(start_sec + 0.1, float(shot.get("end_sec", start_sec + 2.0)))
	var shot_progress := clampf((t - start_sec) / (end_sec - start_sec), 0.0, 1.0)
	var ease_prog := smoothstep(0.0, 1.0, shot_progress)

	var target_char: Node3D = characters.get(target_id, null)
	if target_char == null and not characters.is_empty():
		var keys := characters.keys()
		target_char = characters[keys[0]]

	var desired_pos := Vector3(0.0, 2.1, 5.1)
	var desired_look := Vector3(0.0, 1.25, -0.8)
	var desired_fov := float(shot.get("fov_deg", 52.0))

	if target_char != null:
		var cpos := target_char.position
		var fwd := -target_char.transform.basis.z.normalized()
		var right := target_char.transform.basis.x.normalized()
		var head_pos := cpos + Vector3(0.0, 1.72, 0.0)
		var chest_pos := cpos + Vector3(0.0, 1.32, 0.0)

		match shot_type:
			"establishing_shot":
				var avg := Vector3.ZERO
				for ch in characters.values():
					avg += ch.position
				avg /= maxf(1.0, float(characters.size()))
				desired_look = avg + Vector3(0.0, 1.25, -0.3)
				desired_pos = avg + Vector3(lerpf(-0.55, 0.35, ease_prog), 2.35, lerpf(6.1, 5.3, ease_prog))
				desired_fov = 60.0
			"wide_shot", "medium_wide":
				var avg2 := Vector3.ZERO
				for ch in characters.values():
					avg2 += ch.position
				avg2 /= maxf(1.0, float(characters.size()))
				desired_look = avg2 + Vector3(0.0, 1.18, 0.0)
				desired_pos = avg2 + Vector3(0.0, 1.98, 5.15 if shot_type == "medium_wide" else 5.55)
				desired_fov = 56.0 if shot_type == "medium_wide" else 60.0
			"overhead_shot", "high_angle":
				desired_look = chest_pos
				desired_pos = cpos + fwd * 2.1 + Vector3(0.35, 3.65 if shot_type == "overhead_shot" else 2.85, 0.0)
				desired_fov = 56.0
			"low_angle":
				desired_look = head_pos
				desired_pos = cpos + fwd * 2.15 + right * 0.25 + Vector3(0.0, 0.48, 0.0)
				desired_fov = 52.0
			"two_shot":
				var sec: Node3D = characters.get(secondary_id, null)
				if sec != null and sec != target_char:
					var mid := (target_char.position + sec.position) * 0.5
					var pair_vec := sec.position - target_char.position
					pair_vec.y = 0.0
					var span := maxf(1.2, pair_vec.length())
					var perp := pair_vec.normalized().cross(Vector3.UP).normalized()
					# Pick the open side facing center of room or positive Z so both characters stay visible in 3/4 view
					if perp.dot(fwd) < 0.0:
						perp = -perp
					desired_look = mid + Vector3(0.0, 1.38, 0.0)
					desired_pos = mid + perp * clampf(span * 1.35, 2.3, 3.6) + Vector3(0.0, 1.66, 0.0)
					desired_fov = 48.0
				else:
					desired_look = chest_pos + Vector3(0.0, 0.14, 0.0)
					desired_pos = cpos + fwd * 2.15 + right * 0.45 + Vector3(0.0, 1.56, 0.0)
					desired_fov = 48.0
			"medium_shot":
				desired_look = chest_pos + Vector3(0.0, 0.15, 0.0)
				desired_pos = cpos + fwd * 1.95 + right * 0.42 + Vector3(0.0, 1.56, 0.0)
				desired_fov = 46.0
			"close_up", "reaction_shot", "focus_pull":
				desired_look = head_pos + Vector3(0.0, -0.04, 0.0)
				desired_pos = cpos + fwd * 1.58 + right * 0.18 + Vector3(0.0, 1.68, 0.0)
				desired_fov = 42.0
			"extreme_close_up":
				desired_look = head_pos
				desired_pos = cpos + fwd * 1.42 + Vector3(0.0, 1.72, 0.0)
				desired_fov = 44.0
			"over_the_shoulder":
				var sec_char: Node3D = characters.get(secondary_id, null)
				if sec_char != null and sec_char != target_char:
					var dir := (target_char.position - sec_char.position).normalized()
					var side := dir.cross(Vector3.UP).normalized()
					desired_pos = sec_char.position - dir * 1.05 + side * 0.62 + Vector3(0.0, 1.74, 0.0)
					desired_look = head_pos
				else:
					desired_pos = cpos + fwd * 2.35 + right * 0.78 + Vector3(0.0, 1.62, 0.0)
					desired_look = head_pos
				desired_fov = 50.0
			"character_tracking":
				desired_look = chest_pos
				desired_pos = cpos + Vector3(0.95, 1.78, 3.0)
				desired_fov = 55.0
			"dolly", "push_in":
				desired_look = head_pos
				desired_pos = cpos + fwd * lerpf(3.2, 1.85, ease_prog) + Vector3(0.26, 1.62, 0.0)
				desired_fov = lerpf(54.0, 44.0, ease_prog)
			"pull_out":
				desired_look = chest_pos
				desired_pos = cpos + fwd * lerpf(1.9, 3.4, ease_prog) + Vector3(0.2, 1.66, 0.0)
				desired_fov = lerpf(46.0, 58.0, ease_prog)
			"orbit_shot":
				var ang := lerpf(-0.48, 0.48, ease_prog)
				desired_look = chest_pos + Vector3(0.0, 0.15, 0.0)
				desired_pos = cpos + Vector3(sin(ang) * 2.65, 1.65, cos(ang) * 2.65)
				desired_fov = 52.0
			"pan", "whip_pan":
				desired_look = chest_pos + right * lerpf(-0.85, 0.85, ease_prog)
				desired_pos = cpos + fwd * 2.85 + Vector3(0.0, 1.60, 0.0)
				desired_fov = 55.0
			"tilt":
				desired_look = cpos + Vector3(0.0, lerpf(0.6, 1.75, ease_prog), 0.0)
				desired_pos = cpos + fwd * 2.5 + Vector3(0.0, 1.25, 0.0)
				desired_fov = 55.0
			"dramatic_zoom":
				desired_look = head_pos
				desired_pos = cpos + fwd * 2.10 + Vector3(0.18, 1.64, 0.0)
				desired_fov = lerpf(58.0, 38.0, ease_prog)
			"snap_zoom", "crash_zoom":
				var fast_p := clampf(shot_progress * 4.0, 0.0, 1.0)
				desired_look = chest_pos + Vector3(0.0, 0.25, 0.0)
				desired_pos = cpos + fwd * lerpf(3.05, 2.35, fast_p) + Vector3(0.0, 1.72, 0.0)
				desired_fov = lerpf(58.0, 48.0, fast_p)
			"camera_shake":
				desired_look = Vector3(cpos.x, maxf(0.85, cpos.y + 0.55), cpos.z)
				desired_pos = Vector3(cpos.x + 0.48, 1.68, cpos.z + 3.15)
				desired_fov = 58.0
				shake = maxf(shake, 0.055)
			"dutch_angle":
				desired_look = head_pos
				desired_pos = cpos + fwd * 2.22 + right * 0.28 + Vector3(0.0, 1.64, 0.0)
				desired_fov = 52.0
				if absf(dutch_deg) < 0.1:
					dutch_deg = 12.0

		# Apply subtle rule-of-thirds / headroom offset cleanly
		if comp_off.size() >= 2 and shot_type in ["medium_shot", "close_up", "two_shot"]:
			desired_look += right * float(comp_off[0]) * 0.25 + Vector3(0.0, float(comp_off[1]) * 0.45, 0.0)

		# Prevent close-up / push_in / dolly from putting camera purely along +-X through a partner actor
		if shot_type in ["medium_shot", "close_up", "extreme_close_up", "dolly", "push_in", "pull_out"]:
			if desired_pos.z < cpos.z + 0.85:
				desired_pos.z = cpos.z + maxf(1.25, cpos.distance_to(desired_pos) * 0.65)

		# Ensure no non-target character blocks the camera sightline
		for other_id in characters.keys():
			if other_id == target_id or other_id == secondary_id:
				continue
			var other: Node3D = characters[other_id]
			var seg_dist := desired_pos.distance_to(other.position + Vector3(0.0, 1.2, 0.0))
			if seg_dist < 1.35:
				desired_pos.z += 0.95
				desired_pos.y = maxf(desired_pos.y, 1.75)

	# When cropping vertical 9:16 -> 3:4, keep wider FOV so headroom remains generous during leaps/levitation
	var ar_mult := 1.08 if aspect_ratio_mode == "3:4" else 1.0
	desired_fov = clampf((desired_fov * ar_mult) / zoom_factor, 24.0, 72.0)

	# Keep camera inside room bounds so it never clips walls or floor
	var min_b := room_bounds.position
	var max_b := room_bounds.position + room_bounds.size
	desired_pos.x = clampf(desired_pos.x, min_b.x, max_b.x)
	desired_pos.y = clampf(desired_pos.y, min_b.y, max_b.y)
	desired_pos.z = clampf(desired_pos.z, min_b.z, max_b.z)

	# Push camera forward slightly if inside a furniture obstacle AABB
	if env_builder != null:
		for box in env_builder.obstacles:
			if box.has_point(desired_pos):
				desired_pos = desired_pos.lerp(desired_look, 0.45)

	var shot_key := str(shot.get("start_sec", 0.0)) + "_" + shot_type + "_" + target_id
	var instant_cut := transition in ["cut", "glitch_cut"] or easing == "snap" or shot_type in ["snap_zoom", "crash_zoom", "reaction_shot"]
	if shot_key != current_shot_key and instant_cut:
		current_pos = desired_pos
		current_look = desired_look
		current_fov = desired_fov
		current_dutch_deg = dutch_deg
	else:
		var smooth := 0.28 if transition == "whip_pan" else 0.14
		current_pos = current_pos.lerp(desired_pos, smooth)
		current_look = current_look.lerp(desired_look, smooth)
		current_fov = lerpf(current_fov, desired_fov, smooth)
		current_dutch_deg = lerpf(current_dutch_deg, dutch_deg, smooth)
	current_shot_key = shot_key

	# Selective Depth-of-Field blur on close-up shots
	if cam_attrs != null:
		cam_attrs.dof_blur_far_enabled = dof_enabled
		if dof_enabled:
			var dist := maxf(1.2, current_pos.distance_to(current_look))
			cam_attrs.dof_blur_far_distance = dist + 1.6

	var shake_offset := Vector3.ZERO
	if shake > 0.001:
		shake_offset = Vector3(
			sin(t * 47.0) * shake,
			cos(t * 53.0) * shake * 0.8,
			sin(t * 31.0) * shake * 0.3
		)

	camera.position = current_pos + shake_offset
	camera.fov = current_fov
	if camera.position.distance_to(current_look) > 0.1:
		camera.look_at(current_look, Vector3.UP)
	camera.rotate_object_local(Vector3.FORWARD, deg_to_rad(current_dutch_deg))
