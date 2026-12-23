extends SceneTree
## Research 20's headless harness (tools/godot_check.py runs it): a godot-skeleton2d export's scene in one
## instance, every clip played through for its events (the root's rig_event signal) and sampled at set times: each
## Bone2D's position, rotation and scale, each Sprite2D's modulate and texture region, written as JSON.
## Args after "--": the scene (res://), the times file ({clip: [seconds]}), the output file (absolute paths).

var heard: Array = []
var player: AnimationPlayer
var scene: Node


func _initialize() -> void:
	scene = (load(OS.get_cmdline_user_args()[0]) as PackedScene).instantiate()
	root.add_child(scene)


func _process(_delta: float) -> bool:  # the first frame: the scene is in the tree now (method tracks call only then)
	var args := OS.get_cmdline_user_args()
	var times: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
	player = scene.get_node("AnimationPlayer")
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.callback_mode_method = AnimationMixer.ANIMATION_CALLBACK_MODE_METHOD_IMMEDIATE
	var bones := scene.find_children("*", "Bone2D", true, false)
	var sprites := scene.find_children("*", "Sprite2D", true, false)
	var out := {"bones": bones.map(func(b): return String(b.name)), "sprites": sprites.map(func(s): return String(s.name))}
	out["signal"] = scene.has_signal("rig_event")
	out["clips"] = {}
	if out["signal"]:
		scene.connect("rig_event", func(name: StringName) -> void: heard.append([String(name), player.current_animation_position]))
	for clip in player.get_animation_list():  # one instance: a clip must set what the one before it moved
		var length := player.get_animation(clip).length
		heard.clear()
		player.play(clip)
		player.advance(0.0)
		var t := 0.0
		while t < length - 0.000001:
			var step := minf(1.0 / 120.0, length - t)
			player.advance(step)
			t += step
		var events := heard.duplicate()
		var samples := []
		for at in times.get(String(clip), []):
			player.play(clip)
			player.seek(at, true)
			var pose := {}
			for b in bones:
				pose[String(b.name)] = [b.position.x, b.position.y, b.rotation, b.scale.x, b.scale.y]
			var look := {}
			for s in sprites:
				var c: Color = s.modulate
				var r := (s.texture as AtlasTexture).region if s.texture is AtlasTexture else Rect2()
				look[String(s.name)] = [c.r, c.g, c.b, c.a, r.position.x, r.position.y]
			samples.append({"time": at, "bones": pose, "sprites": look})
		out["clips"][String(clip)] = {"length": length, "events": events, "samples": samples}
	var f := FileAccess.open(args[2], FileAccess.WRITE)
	f.store_string(JSON.stringify(out))
	f.close()
	return true  # quit
