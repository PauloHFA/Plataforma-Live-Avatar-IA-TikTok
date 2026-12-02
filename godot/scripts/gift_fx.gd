extends Node2D
class_name GiftFX

@onready var banner_label: Label = $GiftBanner
@onready var burst_particles: CPUParticles2D = $BurstParticles
@onready var sfx_player: AudioStreamPlayer = get_node_or_null(^"SFXPlayer")
var _hide_timer: float = 0.0
var _sfx_cache: Dictionary = {}


func _process(delta: float) -> void:
	if _hide_timer > 0.0:
		_hide_timer -= delta
		if _hide_timer <= 0.0 and banner_label != null:
			banner_label.visible = false


func _build_chime_wav(tier: int) -> AudioStreamWAV:
	var key := clampi(tier, 1, 5)
	if _sfx_cache.has(key):
		return _sfx_cache[key]

	var sample_rate := 22050
	var notes: Array = [523.25, 659.25]
	if key == 2:
		notes = [523.25, 659.25, 783.99]
	elif key == 3:
		notes = [587.33, 739.99, 880.0, 1174.66]
	elif key == 4:
		notes = [523.25, 659.25, 783.99, 1046.5, 1318.5]
	elif key >= 5:
		notes = [440.0, 554.37, 659.25, 880.0, 1108.73, 1318.5]

	var note_dur := 0.095 if key < 4 else 0.115
	var total_samples := int(float(sample_rate) * note_dur * float(notes.size()))
	var pcm := PackedByteArray()
	pcm.resize(total_samples * 2)

	var per_note := int(float(sample_rate) * note_dur)
	for n_idx in range(notes.size()):
		var freq: float = float(notes[n_idx])
		for s in range(per_note):
			var idx := n_idx * per_note + s
			if idx >= total_samples:
				break
			var t := float(s) / float(sample_rate)
			var env := clampf(1.0 - (float(s) / float(per_note)), 0.0, 1.0)
			var val := sin(TAU * freq * t) * 0.45 * env
			var sample_i16 := int(clampf(val, -1.0, 1.0) * 32767.0)
			pcm.encode_s16(idx * 2, sample_i16)

	var stream := AudioStreamWAV.new()
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = sample_rate
	stream.stereo = false
	stream.data = pcm
	_sfx_cache[key] = stream
	return stream


func _str_field(d: Dictionary, key: String, fallback: String = "") -> String:
	var val = d.get(key)
	return str(val) if val != null else fallback


func trigger(cmd: Dictionary) -> void:
	var gift_name := _str_field(cmd, "gift", "Presente")
	var user_name := _str_field(cmd, "user", "Visitante")
	var repeat := int(cmd.get("repeat", 1))
	var tier := int(cmd.get("tier", 1))

	if banner_label != null:
		banner_label.text = "%s enviou %s x%d (T%d)!" % [user_name, gift_name, repeat, tier]
		banner_label.visible = true
		_hide_timer = 4.0 if tier < 3 else 8.0

	if burst_particles != null:
		burst_particles.amount = mini(120, 12 * tier)
		burst_particles.restart()
		burst_particles.emitting = true

	if sfx_player != null:
		sfx_player.stream = _build_chime_wav(tier)
		sfx_player.play()
