extends Node3D

const MeshUtils = preload("res://scripts/mesh_utils.gd")

## VoxelRiot 3.0 Procedural Blocky Vehicles (6) & Animals (3)

var _vehicles: Array[Dictionary] = []
var _animals: Array[Dictionary] = []


func clear() -> void:
	for c in get_children():
		c.queue_free()
	_vehicles.clear()
	_animals.clear()


func setup(vehicle_tracks: Array, animal_tracks: Array, env_id: String, seed_val: int = 42) -> void:
	clear()

	# Spawn default parked street vehicles automatically in outdoor road sets if none specified
	var effective_vehicles: Array = vehicle_tracks.duplicate()
	if effective_vehicles.is_empty() and env_id in ["neighborhood_street", "suburban_exterior", "city_intersection", "parking_lot", "city_street"]:
		effective_vehicles.append({
			"vehicle_id": "car",
			"color": "#2563EB",
			"position": [-2.85, 0.0, -3.2],
			"yaw_deg": 90.0,
		})
		effective_vehicles.append({
			"vehicle_id": "van",
			"color": "#15803D",
			"position": [2.75, 0.0, -3.2],
			"yaw_deg": -90.0,
		})

	for v_i in range(effective_vehicles.size()):
		var vc: Dictionary = effective_vehicles[v_i]
		var vtype := str(vc.get("vehicle_id", vc.get("type", "car")))
		var pos_arr: Array = vc.get("position", [-2.5, 0.0, -3.0])
		var pos := Vector3(float(pos_arr[0]), float(pos_arr[1]), float(pos_arr[2]))
		var end_arr: Array = vc.get("end_position", pos_arr)
		var end_pos := Vector3(float(end_arr[0]), float(end_arr[1]), float(end_arr[2]))
		var color_hex := str(vc.get("color", ""))
		var built := _build_vehicle(vtype, color_hex)
		built["node"].position = pos
		built["node"].rotation.y = deg_to_rad(float(vc.get("yaw_deg", 0.0)))
		built["start_pos"] = pos
		built["end_pos"] = end_pos
		built["start_sec"] = float(vc.get("start_sec", 0.0))
		built["end_sec"] = float(vc.get("end_sec", 999.0))
		built["type"] = vtype
		_vehicles.append(built)

	for a_i in range(animal_tracks.size()):
		var ac: Dictionary = animal_tracks[a_i]
		var atype := str(ac.get("animal_id", ac.get("type", "dog")))
		var pos_arr: Array = ac.get("position", [1.8, 0.0, 0.6])
		var pos := Vector3(float(pos_arr[0]), float(pos_arr[1]), float(pos_arr[2]))
		var anim := str(ac.get("animation", "idle"))
		var node := _build_animal(atype, seed_val + a_i)
		node.position = pos
		node.rotation.y = deg_to_rad(float(ac.get("yaw_deg", 180.0)))
		_animals.append({"node": node, "base_pos": pos, "type": atype, "anim": anim, "phase": float(a_i) * 1.4})


func update(t: float) -> void:
	for v in _vehicles:
		var node: Node3D = v["node"]
		var s: float = v["start_sec"]
		var e: float = maxf(s + 0.1, v["end_sec"])
		var sp: Vector3 = v["start_pos"]
		var ep: Vector3 = v["end_pos"]
		if sp.distance_to(ep) > 0.1:
			var prog := clampf((t - s) / (e - s), 0.0, 1.0)
			node.position = sp.lerp(ep, prog)
			for w in (v["wheels"] as Array):
				(w as Node3D).rotation.x = t * 9.0
		if v["siren_l"] != null and v["siren_r"] != null:
			var flip := int(t * 6.0) % 2 == 0
			(v["siren_l"] as MeshInstance3D).visible = flip
			(v["siren_r"] as MeshInstance3D).visible = not flip

	for a in _animals:
		var node: Node3D = a["node"]
		var bp: Vector3 = a["base_pos"]
		var anim: String = a["anim"]
		var ph: float = a["phase"]
		match anim:
			"walk", "run":
				node.position = bp + Vector3(sin(t * 2.0 + ph) * 0.65, absf(sin(t * 10.0 + ph)) * 0.08, 0.0)
			"jump":
				node.position = bp + Vector3(0.0, absf(sin(t * 6.5 + ph)) * 0.38, 0.0)
			"look_around":
				node.rotation.y = PI + sin(t * 2.2 + ph) * 0.45


func _mat(hex_str: String, roughness: float = 0.48, emission: float = 0.0, alpha: float = 1.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	var c := Color.html(hex_str)
	m.albedo_color = Color(c.r, c.g, c.b, alpha)
	m.roughness = roughness
	if alpha < 0.99:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if emission > 0.0:
		m.emission_enabled = true
		m.emission = c
		m.emission_energy_multiplier = emission
	return m


func _part(parent: Node3D, sz: Vector3, pos: Vector3, mat: Material, rot_deg: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = MeshUtils.get_beveled_box(sz, 0.025)
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	parent.add_child(mi)
	return mi


func _build_vehicle(vtype: String, color_override: String) -> Dictionary:
	var root := Node3D.new()
	add_child(root)

	var body_c := "#2563EB"
	var len_z := 2.7
	var width_x := 1.45
	var cab_h := 0.56
	var cab_len := 1.45
	match vtype:
		"van":
			body_c = "#15803D"
			len_z = 3.05
			cab_len = 2.15
			cab_h = 0.68
		"truck":
			body_c = "#EA580C"
			len_z = 3.55
			width_x = 1.60
			cab_len = 1.2
			cab_h = 0.72
		"bus":
			body_c = "#FACC15"
			len_z = 4.4
			width_x = 1.65
			cab_len = 4.0
			cab_h = 0.85
		"police_car":
			body_c = "#0F172A"
		"emergency_ambulance":
			body_c = "#F8FAFC"
			len_z = 3.2
			cab_len = 2.45
			cab_h = 0.75

	if not color_override.is_empty():
		body_c = color_override

	var body_mat := _mat(body_c, 0.35)
	var trim_mat := _mat("#E2E8F0", 0.35)
	var glass_mat := _mat("#BAE6FD", 0.15, 0.25, 0.75)
	var tire_mat := _mat("#111827", 0.85)
	var rim_mat := _mat("#CBD5E1", 0.25)
	var head_mat := _mat("#FEF08A", 0.15, 1.8)
	var tail_mat := _mat("#EF4444", 0.2, 1.4)

	# Lower chassis
	_part(root, Vector3(width_x, 0.56, len_z), Vector3(0.0, 0.44, 0.0), body_mat)
	# Cabin / roof
	_part(root, Vector3(width_x * 0.88, cab_h, cab_len), Vector3(0.0, 0.72 + cab_h * 0.5, 0.08 if vtype != "truck" else -0.65), body_mat if vtype != "police_car" else trim_mat)
	# Glass windshield & side windows
	_part(root, Vector3(width_x * 0.80, cab_h * 0.65, cab_len * 0.90), Vector3(0.0, 0.74 + cab_h * 0.48, 0.06 if vtype != "truck" else -0.65), glass_mat)
	# Bumpers + headlights + taillights
	_part(root, Vector3(width_x * 0.96, 0.16, 0.14), Vector3(0.0, 0.24, -len_z * 0.5 - 0.04), trim_mat)
	_part(root, Vector3(width_x * 0.96, 0.16, 0.14), Vector3(0.0, 0.24, len_z * 0.5 + 0.04), trim_mat)
	for side_x in [-width_x * 0.34, width_x * 0.34]:
		_part(root, Vector3(0.24, 0.15, 0.08), Vector3(side_x, 0.46, -len_z * 0.5 - 0.02), head_mat)
		_part(root, Vector3(0.24, 0.15, 0.08), Vector3(side_x, 0.46, len_z * 0.5 + 0.02), tail_mat)

	if vtype == "police_car":
		_part(root, Vector3(width_x * 0.92, 0.28, 1.05), Vector3(0.0, 0.48, 0.05), trim_mat)
	elif vtype == "emergency_ambulance":
		_part(root, Vector3(width_x * 0.98, 0.12, 2.2), Vector3(0.0, 0.48, 0.2), _mat("#DC2626", 0.35))

	var wheels: Array[Node3D] = []
	var wz := len_z * 0.32
	for wx in [-width_x * 0.48, width_x * 0.48]:
		for z_pos in [-wz, wz]:
			var wheel := Node3D.new()
			wheel.position = Vector3(wx, 0.24, z_pos)
			root.add_child(wheel)
			_part(wheel, Vector3(0.18, 0.44, 0.44), Vector3.ZERO, tire_mat)
			_part(wheel, Vector3(0.20, 0.22, 0.22), Vector3.ZERO, rim_mat)
			wheels.append(wheel)

	var siren_l: MeshInstance3D = null
	var siren_r: MeshInstance3D = null
	if vtype in ["police_car", "emergency_ambulance"]:
		var roof_y := 0.72 + cab_h + 0.08
		siren_l = _part(root, Vector3(0.32, 0.12, 0.18), Vector3(-0.22, roof_y, 0.05), _mat("#EF4444", 0.15, 2.2))
		siren_r = _part(root, Vector3(0.32, 0.12, 0.18), Vector3(0.22, roof_y, 0.05), _mat("#3B82F6", 0.15, 2.2))

	return {"node": root, "wheels": wheels, "siren_l": siren_l, "siren_r": siren_r}


func _build_animal(atype: String, seed_val: int) -> Node3D:
	var root := Node3D.new()
	add_child(root)
	var body_c := "#D97706" if atype == "dog" else ("#94A3B8" if atype == "cat" else "#38BDF8")
	var m_body := _mat(body_c, 0.65)
	var m_eye := _mat("#0F172A", 0.2)
	var m_nose := _mat("#F472B6" if atype == "cat" else "#1E293B", 0.4)

	if atype == "bird":
		_part(root, Vector3(0.24, 0.22, 0.30), Vector3(0.0, 0.20, 0.0), m_body)
		_part(root, Vector3(0.08, 0.06, 0.12), Vector3(0.0, 0.22, -0.20), _mat("#FACC15", 0.4))
		_part(root, Vector3(0.06, 0.05, 0.05), Vector3(-0.08, 0.25, -0.13), m_eye)
		_part(root, Vector3(0.06, 0.05, 0.05), Vector3(0.08, 0.25, -0.13), m_eye)
		return root

	var len := 0.62 if atype == "dog" else 0.52
	_part(root, Vector3(0.30, 0.26, len), Vector3(0.0, 0.30, 0.0), m_body)
	_part(root, Vector3(0.32, 0.28, 0.28), Vector3(0.0, 0.42, -len * 0.48), m_body)
	_part(root, Vector3(0.07, 0.12, 0.07), Vector3(-0.12, 0.58, -len * 0.45), m_body)
	_part(root, Vector3(0.07, 0.12, 0.07), Vector3(0.12, 0.58, -len * 0.45), m_body)
	_part(root, Vector3(0.055, 0.055, 0.04), Vector3(-0.08, 0.46, -len * 0.48 - 0.14), m_eye)
	_part(root, Vector3(0.055, 0.055, 0.04), Vector3(0.08, 0.46, -len * 0.48 - 0.14), m_eye)
	_part(root, Vector3(0.08, 0.06, 0.05), Vector3(0.0, 0.38, -len * 0.48 - 0.15), m_nose)
	# 4 paws & tail
	for lx in [-0.10, 0.10]:
		for lz in [-len * 0.35, len * 0.35]:
			_part(root, Vector3(0.08, 0.22, 0.08), Vector3(lx, 0.11, lz), m_body)
	_part(root, Vector3(0.06, 0.06, 0.26), Vector3(0.0, 0.36, len * 0.55), m_body, Vector3(32, 0, float(seed_val % 15)))
	return root
