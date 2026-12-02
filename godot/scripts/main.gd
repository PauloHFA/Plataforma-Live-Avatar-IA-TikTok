extends Node2D

@onready var net_client = $NetClient
@onready var avatar = $Avatar
@onready var gift_fx = $GiftFX
@onready var overlay_ui = $OverlayUI
@onready var safe_mode_ui = $SafeModeUI
@onready var scene_director = $SceneDirector


func _ready() -> void:
	net_client.command_received.connect(_on_command_received)
	avatar.speech_started.connect(_on_speech_started)
	avatar.speech_finished.connect(_on_speech_finished)


func _str_field(d: Dictionary, key: String, fallback: String = "") -> String:
	var val = d.get(key)
	return str(val) if val != null else fallback


func _on_command_received(cmd: Dictionary) -> void:
	var kind := _str_field(cmd, "cmd")
	match kind:
		"speak":
			if overlay_ui != null and bool(cmd.get("caption", true)):
				overlay_ui.show_caption(_str_field(cmd, "text"))
			avatar.speak_command(cmd)
		"gift_fx":
			gift_fx.trigger(cmd)
			avatar.react_to_gift(int(cmd.get("tier", 1)))
		"overlay":
			overlay_ui.handle_overlay_command(cmd)
		"safe_mode":
			var on := bool(cmd.get("on", false))
			avatar.set_safe_mode(on)
			safe_mode_ui.set_active(on, _str_field(cmd, "reason"))
		"stop_speech":
			avatar.stop_all()
		"scene":
			scene_director.apply_scene_command(cmd)
			var scene_mood := _str_field(cmd, "mood")
			if scene_mood != "" and avatar.has_method("apply_mood"):
				avatar.apply_mood(scene_mood)
			var scene_action := _str_field(cmd, "action")
			if scene_action != "":
				avatar.trigger_gesture(scene_action, 3.2, 1.1)


func _on_speech_started(utterance_id: String) -> void:
	net_client.send_json({"type": "speech_started", "id": utterance_id})


func _on_speech_finished(utterance_id: String) -> void:
	net_client.send_json({"type": "speech_finished", "id": utterance_id})
