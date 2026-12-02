extends Node
class_name SceneDirector

@onready var bg_rect: ColorRect = get_node_or_null(^"../Background")


func _str_field(d: Dictionary, key: String, fallback: String = "") -> String:
	var val = d.get(key)
	return str(val) if val != null else fallback


func apply_scene_command(cmd: Dictionary) -> void:
	var color_hex := _str_field(cmd, "color_hex")
	if color_hex != "" and bg_rect != null:
		bg_rect.color = Color.html(color_hex)

	var scene_name := _str_field(cmd, "scene_name")
	if scene_name == "neon_arcade" and bg_rect != null:
		bg_rect.color = Color(0.10, 0.04, 0.22, 1.0)
	elif scene_name == "studio_space" and bg_rect != null:
		bg_rect.color = Color(0.05, 0.08, 0.16, 1.0)
