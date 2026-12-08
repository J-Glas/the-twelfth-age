extends Node2D

# Phase 01 preview: shows the generated stone-age warrior reference and plays
# the generated 4-frame walk cycle (assets imported from assets/approved).

@onready var anim: AnimatedSprite2D = $Walk
@onready var ref: Sprite2D = $Reference

func _ready() -> void:
	var frames := SpriteFrames.new()
	frames.add_animation("walk")
	frames.set_animation_loop("walk", true)
	frames.set_animation_speed("walk", 8.0)
	for i in range(4):
		var tex := load("res://assets/sprites/walk_right_%d.png" % i)
		frames.add_frame("walk", tex)
	anim.sprite_frames = frames
	anim.play("walk")
	ref.texture = load("res://assets/sprites/stone_warrior.png")
	print("Age Evolution preview: walk animation playing (4 frames @ 8 fps)")
	if OS.get_environment("AGEEVO_SHOT") != "":
		await get_tree().process_frame
		await get_tree().process_frame
		var img := get_viewport().get_texture().get_image()
		img.save_png(OS.get_environment("AGEEVO_SHOT"))
		print("screenshot saved to ", OS.get_environment("AGEEVO_SHOT"))
