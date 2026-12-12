# Presentation settings candidate

Apply `animation_state_blend.patch` first, then `presentation_settings.patch`.
The keyboard focus patch can be applied in either order. The new file is
`user://presentation_settings.json` in Godot's local user profile. Removing it
resets all seven values to the current game defaults. The profile contains no
match data, identifier or network setting.

The smoke suite writes a separate temporary file inside `game/tests/`, verifies
the real Battle startup and restart path, and removes that file. It never reads
or writes the owner's normal local profile. A malformed file is ignored; valid
fields in an otherwise invalid file still load. The packed build and rendered
settings controls remain to be checked by the production integration owner.
