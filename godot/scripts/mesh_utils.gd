class_name VoxelMeshUtils
extends RefCounted

## Shared procedural watertight chamfered/beveled box mesh builder & cache.

static var _cache: Dictionary = {}


static func get_beveled_box(box_size: Vector3, bevel: float = 0.025) -> ArrayMesh:
	var safe_bevel := clampf(bevel, 0.002, minf(box_size.x, minf(box_size.y, box_size.z)) * 0.36)
	var key := "%s:%.3f" % [str(box_size.snapped(Vector3(0.005, 0.005, 0.005))), safe_bevel]
	if _cache.has(key):
		return _cache[key]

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
	_cache[key] = out_mesh
	return out_mesh
