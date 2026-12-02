extends CanvasLayer
class_name OverlayUI

@onready var ai_badge: Label = $TopBar/AIBadge
@onready var goal_label: Label = $TopBar/GoalLabel
@onready var donors_label: Label = $SidePanel/TopDonorsLabel
@onready var gifts_label: Label = $SidePanel/RecentGiftsLabel
@onready var poll_label: Label = get_node_or_null(^"RightPanel/PollLabel")
@onready var hall_label: Label = get_node_or_null(^"RightPanel/HallLabel")
@onready var caption_label: Label = $BottomCaption/CaptionLabel


func _ready() -> void:
	if ai_badge != null:
		ai_badge.text = "Avatar de IA (Em tempo real)"


func show_caption(text: String) -> void:
	if caption_label != null:
		caption_label.text = text


func _str_field(d: Dictionary, key: String, fallback: String = "") -> String:
	var val = d.get(key)
	return str(val) if val != null else fallback


func handle_overlay_command(cmd: Dictionary) -> void:
	var kind := _str_field(cmd, "type")
	var data = cmd.get("data")

	match kind:
		"ai_badge":
			if ai_badge != null and typeof(data) == TYPE_DICTIONARY:
				ai_badge.text = _str_field(data, "label", "Avatar de IA")
				ai_badge.visible = bool(data.get("visible", true))
		"goal":
			if goal_label != null and typeof(data) == TYPE_DICTIONARY:
				var title := _str_field(data, "title", "Meta")
				var current := int(data.get("current", 0))
				var target := int(data.get("target", 5000))
				goal_label.text = "%s: %d / %d" % [title, current, target]
		"top_donors":
			if donors_label != null and typeof(data) == TYPE_ARRAY:
				var lines: PackedStringArray = ["Top Doadores:"]
				for item in data:
					if typeof(item) == TYPE_DICTIONARY:
						lines.append("• %s (%d)" % [_str_field(item, "nick", "?"), int(item.get("total_coins", 0))])
				donors_label.text = "\n".join(lines)
		"recent_gifts":
			if gifts_label != null and typeof(data) == TYPE_ARRAY:
				var glines: PackedStringArray = ["Últimos Presentes:"]
				for item in data.slice(0, 5):
					if typeof(item) == TYPE_DICTIONARY:
						glines.append("• %s: %s x%d" % [
							_str_field(item, "nick", "?"),
							_str_field(item, "gift", "Gift"),
							int(item.get("repeat", 1)),
						])
				gifts_label.text = "\n".join(glines)
		"poll":
			if poll_label != null and typeof(data) == TYPE_DICTIONARY:
				var question := _str_field(data, "question", "Enquete")
				var opt_a: Dictionary = data.get("a", {}) if typeof(data.get("a")) == TYPE_DICTIONARY else {}
				var opt_b: Dictionary = data.get("b", {}) if typeof(data.get("b")) == TYPE_DICTIONARY else {}
				var votes_a := int(opt_a.get("votes", 0))
				var votes_b := int(opt_b.get("votes", 0))
				var total := maxi(1, votes_a + votes_b)
				var pct_a := int(round((float(votes_a) / float(total)) * 100.0))
				var pct_b := int(round((float(votes_b) / float(total)) * 100.0))
				poll_label.text = "Enquete: %s\nA) %s: %d (%d%%)\nB) %s: %d (%d%%)\nUse !votar a ou !votar b" % [
					question,
					_str_field(opt_a, "label", "A"),
					votes_a,
					pct_a,
					_str_field(opt_b, "label", "B"),
					votes_b,
					pct_b,
				]
				poll_label.visible = true
		"hall_of_live":
			if hall_label != null and typeof(data) == TYPE_ARRAY:
				var hlines: PackedStringArray = ["Hall da Live:"]
				for item in data.slice(-5):
					if typeof(item) == TYPE_DICTIONARY:
						hlines.append("★ %s — %s (%d)" % [
							_str_field(item, "nick", "?"),
							_str_field(item, "gift", "Lendário"),
							int(item.get("coins", 0)),
						])
				hall_label.text = "\n".join(hlines)
				hall_label.visible = hlines.size() > 1
