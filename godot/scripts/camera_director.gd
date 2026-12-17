class_name CameraDirector
extends Node3D

## Director-controlled cinematic 9:16 portrait camera with easing,
## comedic reaction framing, shake, dutch tilt, and wall/prop clipping prevention.

var camera: Camera3D
var env_builder: Node3D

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
	camera.far = 60.0
	camera.keep_aspect = Camera3D.KEEP_HEIGHT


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
	var start_sec := float(shot.get("start_sec", 0.0))
	var end_sec := maxf(start_sec + 0.1, float(shot.get("end_sec", start_sec + 2.0)))
	var shot_progress := clampf((t - start_sec) / (end_sec - start_sec), 0.0, 1.0)

	var target_char: Node3D = characters.get(target_id, null)
	if target_char == null and not characters.is_empty():
		var keys := characters.keys()
		target_char = characters[keys[0]]

	var desired_pos := Vector3(0.0, 2.1, 5.1)
	var desired_look := Vector3(0.0, 1.25, -0.8)
	var desired_fov := 54.0

	if target_char != null:
		var cpos := target_char.position
		var fwd := -target_char.transform.basis.z.normalized()
		var right := target_char.transform.basis.x.normalized()
		var head_pos := cpos + Vector3(0.0, 1.72, 0.0)
		var chest_pos := cpos + Vector3(0.0, 1.32, 0.0)

		match shot_type:
			"wide_shot":
				var avg := Vector3.ZERO
				for ch in characters.values():
					avg += ch.position
				avg /= maxf(1.0, float(characters.size()))
				desired_look = avg + Vector3(0.0, 1.15, 0.0)
				desired_pos = avg + Vector3(0.0, 2.05, 5.4)
				desired_fov = 64.0
			"medium_shot":
				desired_look = chest_pos + Vector3(0.0, 0.14, 0.0)
				desired_pos = cpos + fwd * 2.45 + right * 0.65 + Vector3(0.0, 1.55, 0.0)
				desired_fov = 58.0
			"close_up", "reaction_shot":
				desired_look = head_pos + Vector3(0.0, -0.06, 0.0)
				desired_pos = cpos + fwd * 2.05 + right * 0.25 + Vector3(0.0, 1.66, 0.0)
				desired_fov = 52.0
			"extreme_close_up":
				desired_look = head_pos
				desired_pos = cpos + fwd * 1.45 + Vector3(0.0, 1.72, 0.0)
				desired_fov = 46.0
			"over_the_shoulder":
				var sec_char: Node3D = characters.get(secondary_id, null)
				if sec_char != null and sec_char != target_char:
					var dir := (target_char.position - sec_char.position).normalized()
					var side := dir.cross(Vector3.UP).normalized()
					desired_pos = sec_char.position - dir * 1.05 + side * 0.65 + Vector3(0.0, 1.75, 0.0)
					desired_look = head_pos
				else:
					desired_pos = cpos + fwd * 2.4 + right * 0.8 + Vector3(0.0, 1.6, 0.0)
					desired_look = head_pos
				desired_fov = 54.0
			"character_tracking":
				desired_look = chest_pos
				desired_pos = cpos + Vector3(0.95, 1.78, 3.0)
				desired_fov = 58.0
			"dolly":
				desired_look = head_pos
				desired_pos = cpos + fwd * lerpf(3.3, 2.0, shot_progress) + Vector3(0.30, 1.60, 0.0)
				desired_fov = 56.0
			"pan":
				desired_look = chest_pos + right * lerpf(-0.9, 0.9, shot_progress)
				desired_pos = cpos + fwd * 2.9 + Vector3(0.0, 1.6, 0.0)
				desired_fov = 58.0
			"tilt":
				desired_look = cpos + Vector3(0.0, lerpf(0.6, 1.75, shot_progress), 0.0)
				desired_pos = cpos + fwd * 2.5 + Vector3(0.0, 1.25, 0.0)
				desired_fov = 56.0
			"dramatic_zoom":
				desired_look = head_pos
				desired_pos = cpos + fwd * 2.15 + Vector3(0.20, 1.64, 0.0)
				desired_fov = lerpf(60.0, 40.0, shot_progress)
			"snap_zoom":
				desired_look = head_pos
				desired_pos = cpos + fwd * 1.78 + Vector3(0.0, 1.66, 0.0)
				desired_fov = 46.0
			"camera_shake":
				desired_look = Vector3(cpos.x, maxf(0.85, cpos.y + 0.55), cpos.z)
				desired_pos = Vector3(cpos.x + 0.5, 1.68, cpos.z + 3.15)
				desired_fov = 62.0
				shake = maxf(shake, 0.08)
			"dutch_angle":
				desired_look = head_pos
				desired_pos = cpos + fwd * 2.25 + right * 0.30 + Vector3(0.0, 1.62, 0.0)
				desired_fov = 54.0
				if absf(dutch_deg) < 0.1:
					dutch_deg = 14.0

		# Ensure no non-target character blocks the camera sightline
		for other_id in characters.keys():
			if other_id == target_id:
				continue
			var other: Node3D = characters[other_id]
			if desired_pos.distance_to(other.position + Vector3(0.0, 1.2, 0.0)) < 1.15:
				desired_pos += right * 0.95
				desired_pos.y = maxf(desired_pos.y, 1.78)

	desired_fov = clampf(desired_fov / zoom_factor, 24.0, 68.0)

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
	var instant_cut := transition in ["cut", "glitch_cut"] or shot_type in ["snap_zoom", "reaction_shot"]
	if shot_key != current_shot_key and instant_cut:
		current_pos = desired_pos
		current_look = desired_look
		current_fov = desired_fov
		current_dutch_deg = dutch_deg
	else:
		var smooth := 0.22 if transition == "whip_pan" else 0.14
		current_pos = current_pos.lerp(desired_pos, smooth)
		current_look = current_look.lerp(desired_look, smooth)
		current_fov = lerpf(current_fov, desired_fov, smooth)
		current_dutch_deg = lerpf(current_dutch_deg, dutch_deg, smooth)
	current_shot_key = shot_key

	# Apply deterministic comedic shake offset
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
