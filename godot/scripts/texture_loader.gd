extends RefCounted

## Static cached loader for Pillow-generated procedural PNG textures under assets/textures/.

static var _tex_cache: Dictionary = {}
static var _custom_root: String = ""


static func set_textures_root(dir_path: String) -> void:
	if not dir_path.is_empty():
		_custom_root = dir_path.rstrip("/")


static func resolve_textures_root() -> String:
	if not _custom_root.is_empty() and DirAccess.dir_exists_absolute(_custom_root):
		return _custom_root
	var godot_dir := ProjectSettings.globalize_path("res://").rstrip("/")
	var repo_root := godot_dir.get_base_dir()
	var candidate := repo_root.path_join("assets/textures")
	if DirAccess.dir_exists_absolute(candidate):
		return candidate
	return godot_dir.path_join("assets/textures")


static func load_tex(rel_path: String) -> ImageTexture:
	if rel_path.is_empty():
		return null
	if _tex_cache.has(rel_path):
		return _tex_cache[rel_path]
	var abs_path := rel_path if rel_path.begins_with("/") else resolve_textures_root().path_join(rel_path)
	if not FileAccess.file_exists(abs_path):
		return null
	var img := Image.load_from_file(abs_path)
	if img == null or img.is_empty():
		return null
	var tex := ImageTexture.create_from_image(img)
	_tex_cache[rel_path] = tex
	return tex
