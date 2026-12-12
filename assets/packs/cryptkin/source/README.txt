CRYPTKIN FREE - 2 animated 16x16 pixel art characters
by callmenath

WHAT'S INSIDE
A knight hero and a slime monster, each with idle, walk, attack, hurt and death
animations (18 frames).

Every frame is 16x16 px and every character faces right (flip horizontally for
left). Scale by whole numbers with nearest filtering to keep the pixels sharp.

ANIMATIONS (one row each in the sheets)
  row 0  idle    4 frames  5 fps   loop
  row 1  walk    4 frames  8 fps   loop
  row 2  attack  4 frames  10 fps
  row 3  hurt    2 frames  8 fps
  row 4  death   4 frames  7 fps

FILES
PNG/sheets/<name>.png           spritesheet, 16x16 frames, 4 columns x 5 rows
PNG/sheets_x4/<name>_x4.png     same sheet scaled x4 (preview / non-pixel engines)
PNG/frames/<name>/...           every frame as its own PNG
PNG/cryptkin.json               rows, frame counts, fps and loop for each animation
GIF/                            animated preview of every animation
Godot4/cryptkin/                sheets + one SpriteFrames (.tres) per character

GODOT 4
1. Copy the Godot4/cryptkin folder into the root of your project (res://cryptkin).
2. Add an AnimatedSprite2D, and in Sprite Frames load cryptkin/frames/<name>.tres.
   The animations idle, walk, attack, hurt and death are ready, with fps and loop set.
3. Face left with flip_h = true.
4. Pixel-perfect: Project Settings > Rendering > Textures > Default Texture
   Filter = Nearest.

OTHER ENGINES
Slice the sheet as a 16x16 grid: one row per animation (see cryptkin.json).
Turn off filtering/smoothing on the texture.

WANT MORE?
The full Cryptkin pack has 8 characters: knight, wizard, rogue, skeleton, goblin,
slime, bat and ghost, with the same animations and Godot files.

LICENSE
CC0 (public domain), see LICENSE.txt. Use it for anything.

MORE FROM CALLMENATH
A new exclusive 16x16 asset pack every month for members: https://ko-fi.com/callmenath
All my packs and tools: https://callmenath.itch.io

LIKED IT?
Please leave a rating on the itch.io page and follow me (https://callmenath.itch.io).
It takes 10 seconds and helps a lot: ratings help other devs find the pack, and
followers get notified when a new pack drops. Thank you!
