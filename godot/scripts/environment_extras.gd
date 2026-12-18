extends RefCounted

const MeshUtils = preload("res://scripts/mesh_utils.gd")

## Detailed Secondary Environment Builders (Bathroom, Backyard, Garage, Gym, Cafeteria,
## Shopping Mall, Convenience Store, Parking Lot, Forest, Laboratory, Underground Facility, etc.)


static func build_extra(
	root: Node3D,
	env_id: String,
	accent_color: Color,
	rng: RandomNumberGenerator,
	add_block: Callable,
	add_beveled: Callable,
	add_desk_and_chair: Callable,
	obstacles: Array[AABB],
	anchors: Dictionary
) -> void:
	match env_id:
		"bathroom":
			add_beveled.call(Vector3(1.9, 0.58, 0.92), Vector3(-2.6, 0.29, -3.2), Color.html("#F8FAFC"), 0.22, true, 0.0, 0.05)
			add_beveled.call(Vector3(1.3, 0.85, 0.65), Vector3(1.6, 0.42, -3.4), Color.html("#E2E8F0"), 0.35, true, 0.0, 0.025)
			add_beveled.call(Vector3(1.1, 0.95, 0.06), Vector3(1.6, 1.85, -3.98), Color.html("#BAE6FD"), 0.12, false, 0.35, 0.015)
		"backyard":
			for x in range(-4, 5):
				add_beveled.call(Vector3(0.92, 1.65, 0.12), Vector3(float(x) * 1.0, 0.82, -4.4), Color.html("#B45309"), 0.78, true, 0.0, 0.02)
			add_beveled.call(Vector3(2.2, 0.12, 2.2), Vector3(-2.2, 0.06, -1.8), Color.html("#38BDF8"), 0.12, false, 0.35, 0.02)
			add_beveled.call(Vector3(1.1, 0.95, 0.65), Vector3(2.3, 0.48, -2.8), Color.html("#334155"), 0.45, true, 0.0, 0.02)
			anchors["grill"] = Vector3(2.3, 0.0, -2.2)
		"garage":
			add_beveled.call(Vector3(4.2, 2.6, 0.18), Vector3(0.0, 1.3, -4.05), Color.html("#E2E8F0"), 0.65, false, 0.0, 0.02)
			add_beveled.call(Vector3(2.2, 0.95, 0.75), Vector3(-2.6, 0.48, -3.2), Color.html("#DC2626"), 0.42, true, 0.0, 0.025)
			add_beveled.call(Vector3(1.4, 1.8, 0.6), Vector3(3.1, 0.9, -3.2), Color.html("#475569"), 0.55, true, 0.0, 0.02)
		"school_gymnasium":
			add_beveled.call(Vector3(0.24, 2.6, 0.24), Vector3(0.0, 1.3, -3.6), Color.html("#334155"), 0.45, true, 0.0, 0.02)
			add_beveled.call(Vector3(1.45, 0.95, 0.12), Vector3(0.0, 2.65, -3.45), Color.html("#F8FAFC"), 0.35, false, 0.0, 0.015)
			add_beveled.call(Vector3(0.45, 0.06, 0.45), Vector3(0.0, 2.35, -3.15), Color.html("#EA580C"), 0.45, false, 0.0, 0.01)
			for gx in [-3.4, 3.4]:
				add_beveled.call(Vector3(1.2, 1.1, 3.8), Vector3(gx, 0.55, -0.8), Color.html("#B45309"), 0.68, true, 0.0, 0.02)
		"cafeteria":
			for tx in [-2.0, 2.0]:
				add_beveled.call(Vector3(2.3, 0.74, 1.05), Vector3(tx, 0.37, -1.6), Color.html("#F8FAFC"), 0.45, true, 0.0, 0.025)
				add_beveled.call(Vector3(2.2, 0.44, 0.38), Vector3(tx, 0.22, -0.78), accent_color, 0.55, false, 0.0, 0.02)
			add_beveled.call(Vector3(4.8, 1.05, 0.92), Vector3(0.0, 0.52, -3.4), Color.html("#475569"), 0.4, true, 0.0, 0.02)
		"supermarket", "convenience_store", "shopping_mall":
			var aisle_count := 3 if env_id == "shopping_mall" else 2
			for i in range(aisle_count):
				var sx := -2.6 + float(i) * 2.6
				add_beveled.call(Vector3(1.05, 2.2, 4.0), Vector3(sx, 1.1, -1.6), Color.html("#E2E8F0"), 0.5, true, 0.0, 0.02)
				for row in range(3):
					add_beveled.call(Vector3(1.12, 0.24, 3.6), Vector3(sx, 0.55 + float(row) * 0.6, -1.6), accent_color if row % 2 == 0 else Color.html("#22C55E"), 0.45, false, 0.0, 0.015)
			add_beveled.call(Vector3(2.4, 0.98, 0.95), Vector3(0.0, 0.49, 1.1), Color.html("#1E293B"), 0.42, true, 0.0, 0.025)
		"restaurant":
			add_beveled.call(Vector3(3.6, 1.05, 0.9), Vector3(0.0, 0.52, -3.2), Color.html("#78350F"), 0.60, true, 0.0, 0.03)
			add_beveled.call(Vector3(2.6, 1.1, 0.08), Vector3(0.0, 2.3, -4.02), accent_color, 0.55, false, 0.0, 0.015)
			add_desk_and_chair.call(Vector3(-1.6, 0.0, 0.4), Color.html("#F8FAFC"), Color.html("#78350F"))
			add_desk_and_chair.call(Vector3(1.6, 0.0, 0.4), Color.html("#F8FAFC"), Color.html("#78350F"))
		"hospital":
			add_beveled.call(Vector3(1.42, 0.66, 2.22), Vector3(-2.3, 0.33, -2.5), Color.html("#E0F2FE"), 0.45, true, 0.0, 0.04)
			add_beveled.call(Vector3(0.82, 1.52, 0.72), Vector3(2.2, 0.76, -2.8), Color.html("#CBD5E1"), 0.38, true, 0.0, 0.025)
			add_beveled.call(Vector3(0.7, 0.22, 0.06), Vector3(0.0, 2.3, -4.02), Color.html("#EF4444"), 0.45, false, 0.2, 0.01)
			add_beveled.call(Vector3(0.22, 0.7, 0.06), Vector3(0.0, 2.3, -4.02), Color.html("#EF4444"), 0.45, false, 0.2, 0.01)
		"police_station", "prison":
			for x in range(-3, 4):
				add_beveled.call(Vector3(0.08, 3.2, 0.08), Vector3(float(x) * 0.65, 1.6, -3.6), Color.html("#334155"), 0.38, false, 0.0, 0.015)
			if env_id == "prison":
				add_beveled.call(Vector3(1.5, 0.45, 2.1), Vector3(-2.5, 0.25, -2.2), Color.html("#475569"), 0.58, true, 0.0, 0.025)
			else:
				add_beveled.call(Vector3(2.2, 0.85, 0.9), Vector3(0.0, 0.42, -2.7), Color.html("#1E293B"), 0.5, true, 0.0, 0.025)
		"laboratory":
			add_beveled.call(Vector3(2.8, 0.88, 0.95), Vector3(0.0, 0.44, -2.9), Color.html("#E2E8F0"), 0.35, true, 0.0, 0.025)
			add_beveled.call(Vector3(0.72, 2.1, 0.72), Vector3(-2.7, 1.05, -3.0), Color.html("#0EA5E9"), 0.15, true, 1.15, 0.06)
			add_beveled.call(Vector3(0.72, 2.1, 0.72), Vector3(2.7, 1.05, -3.0), Color.html("#22D3EE"), 0.15, true, 1.15, 0.06)
			add_beveled.call(Vector3(1.6, 0.9, 0.08), Vector3(0.0, 2.15, -4.02), Color.html("#0F172A"), 0.2, false, 0.8, 0.015)
		"underground_facility":
			add_beveled.call(Vector3(0.95, 2.9, 0.95), Vector3(-3.3, 1.45, -3.2), Color.html("#334155"), 0.45, true, 0.0, 0.03)
			add_beveled.call(Vector3(0.95, 2.9, 0.95), Vector3(3.3, 1.45, -3.2), Color.html("#334155"), 0.45, true, 0.0, 0.03)
			add_beveled.call(Vector3(2.4, 1.15, 0.85), Vector3(0.0, 0.58, -3.2), Color.html("#1E293B"), 0.38, true, 0.0, 0.02)
			add_block.call(Vector3(2.0, 0.55, 0.08), Vector3(0.0, 1.42, -3.4), Color.html("#EF4444"), 0.2, false, 1.4)
		"haunted_house":
			add_beveled.call(Vector3(3.4, 0.035, 2.7), Vector3(0.0, 0.018, -0.2), Color.html("#4C1D95"), 0.9, false, 0.0, 0.012)
			add_beveled.call(Vector3(1.85, 0.84, 0.92), Vector3(0.0, 0.42, -2.75), Color.html("#18181B"), 0.75, true, 0.0, 0.03)
			for cx in [-0.55, 0.55]:
				add_beveled.call(Vector3(0.12, 0.38, 0.12), Vector3(cx, 1.03, -2.70), Color.html("#E2E8F0"), 0.5, false, 0.0, 0.018)
				add_beveled.call(Vector3(0.09, 0.14, 0.09), Vector3(cx, 1.28, -2.70), Color.html("#F59E0B"), 0.2, false, 2.4, 0.015)
			add_beveled.call(Vector3(1.42, 1.85, 0.12), Vector3(0.0, 2.25, -4.02), Color.html("#451A03"), 0.65, false, 0.0, 0.025)
		"office":
			add_beveled.call(Vector3(2.1, 0.78, 0.9), Vector3(0.0, 0.39, -2.8), Color.html("#334155"), 0.48, true, 0.0, 0.025)
			add_beveled.call(Vector3(0.85, 0.52, 0.08), Vector3(0.0, 1.08, -3.0), accent_color, 0.28, false, 0.75, 0.015)
			add_beveled.call(Vector3(0.75, 1.45, 0.75), Vector3(3.1, 0.72, -3.0), Color.html("#CBD5E1"), 0.45, true, 0.0, 0.025)
		"space_station":
			add_beveled.call(Vector3(2.6, 0.92, 0.85), Vector3(0.0, 0.46, -2.9), Color.html("#334155"), 0.38, true, 0.0, 0.03)
			add_beveled.call(Vector3(2.2, 0.25, 0.12), Vector3(0.0, 1.05, -2.8), accent_color, 0.2, false, 1.4, 0.015)
			add_block.call(Vector3(2.9, 1.35, 0.14), Vector3(0.0, 2.35, -3.98), Color.html("#0EA5E9"), 0.18, false, 0.65)
		"forest":
			for i in range(8):
				var ang := float(i) * (TAU / 8.0)
				var rad := rng.randf_range(3.2, 5.8)
				var tx := cos(ang) * rad
				var tz := sin(ang) * rad - 1.5
				add_beveled.call(Vector3(0.45, 2.3, 0.45), Vector3(tx, 1.15, tz), Color.html("#78350F"), 0.82, true, 0.0, 0.03)
				add_beveled.call(Vector3(2.1, 1.4, 2.1), Vector3(tx, 2.6, tz), Color.html("#15803D"), 0.82, false, 0.0, 0.09)
				add_beveled.call(Vector3(1.4, 1.0, 1.4), Vector3(tx, 3.6, tz), Color.html("#22C55E"), 0.82, false, 0.0, 0.08)
		"park", "playground", "school_playground":
			for x in [-3.4, 3.4]:
				add_beveled.call(Vector3(0.42, 1.9, 0.42), Vector3(x, 0.95, -2.8), Color.html("#78350F"), 0.80, true, 0.0, 0.03)
				add_beveled.call(Vector3(1.85, 1.25, 1.85), Vector3(x, 2.25, -2.8), accent_color, 0.82, false, 0.0, 0.08)
			add_beveled.call(Vector3(1.95, 0.10, 0.62), Vector3(0.0, 0.46, -1.75), Color.html("#B45309"), 0.65, true, 0.0, 0.02)
			add_beveled.call(Vector3(1.95, 0.52, 0.10), Vector3(0.0, 0.78, -2.02), Color.html("#92400E"), 0.68, false, 0.0, 0.02)
			if env_id in ["playground", "school_playground"]:
				add_beveled.call(Vector3(1.2, 1.8, 1.2), Vector3(-2.1, 0.9, -2.4), Color.html("#EF4444"), 0.45, true, 0.0, 0.04)
				add_beveled.call(Vector3(0.7, 0.15, 1.9), Vector3(-1.1, 0.75, -1.5), Color.html("#FACC15"), 0.4, false, 0.0, 0.02)
		"parking_lot":
			for lx in range(-3, 4, 2):
				add_block.call(Vector3(0.14, 0.02, 4.5), Vector3(float(lx) * 1.4, 0.015, -2.0), Color.html("#F8FAFC"), 0.7, false)
			add_beveled.call(Vector3(0.18, 3.6, 0.18), Vector3(-3.8, 1.8, -3.5), Color.html("#1E293B"), 0.4, true, 0.0, 0.02)
			add_beveled.call(Vector3(0.55, 0.24, 0.44), Vector3(-3.6, 3.6, -3.5), Color.html("#FEF08A"), 0.15, false, 1.5, 0.03)
