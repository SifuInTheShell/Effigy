# Changelog

What changed for people who use Effigy, newest first. Each release's download and install notes are on the
[releases page](https://github.com/SifuInTheShell/Effigy/releases); what was built and measured, milestone by
milestone, is in [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md) §4.

## 0.6.0 (2026-12-23)

Checked on the reference laptop (2026-12-04 and 12-06, [docs/LAPTOP.md](docs/LAPTOP.md) part 10): the 2D steps, a
set drawn alike, an animated background, and every export in Godot 4.7. Still open: opening the Spine exports in the
Spine editor; Godot's terrain painter with a tile-transition set (below); the finger and animation editor checks of
0.5.0 (parts 6 and 7).

### 2D: a workflow of its own

- **Stages.** A 2D asset's task row is **Picture**, **Clean**, **Parts**, **Animate** and **Finish**, like a 3D
  asset's, with each 2D tool under its stage.
- **Collision outlines.** The 2D exports carry the sprite's outline for the game's physics: Godot gets a
  `StaticBody2D` with a `CollisionPolygon2D`, Unreal a `.collision.json`. On by default for a single picture, off
  for an animation.
- **One atlas for many assets.** Select 2D assets in the Library → batch export → **One atlas for all of them**:
  every sprite trimmed and packed into shared pages, with a Godot `SpriteFrames` per asset and a plain JSON.
- **Tile transitions.** Two seamless tiles (grass and dirt, say) become Godot's Match Corners terrain set of 16
  under **Parts**, exported as a Godot `TileSet` with both terrains. Known limit: Godot's terrain painter can leave
  a wavy edge or a hard join in places; place those tiles by hand.
- **UI panels.** A picture of kind UI panel → **Parts** → **Nine-slice panel**: the border found and exported as a
  Godot `NinePatchRect` and `StyleBoxTexture` (Unreal: the margins in a JSON), so panels and buttons stretch
  without blurring their corners.
- **A set drawn alike.** New asset → 2D → **A set drawn alike**: a list of subjects (icons, items, portraits) drawn
  in one style into one library folder, optionally as pixel art on one palette, with progress and Stop.

### 2D: skeletal animation for Spine and Godot

- **Animated symbols.** Under **Animate**, **Skeletal clips** rigs a picture with 2D bones and gives it slot-game
  clips: idle, float, anticipation, land, win, big win, dim, transform, pulse, pop, plus a **shine** sweep inside
  the outline. Templates: **In the middle**, **Standing on its bottom**, **Hanging from its top** (it swings) and
  **Letters or cards** (each piece moves in turn). Strength, length and looping per clip; clips change later without redoing the art.
- **Win effects.** New asset → 2D → **A win effect**: turning light rays and a burst of coins or stars, to play
  behind and over any symbol; **sparkle** twinkles on a symbol.
- **Animated backgrounds.** On a parallax layers version, **Animated background** sways the layers in parallax in
  an 8-second seamless loop.
- **Frame loops.** A flame or coin drawn as frames (pixel editor or Pixelize) plays as the body while the clips move
  it.
- **Sound cues.** Clips carry events at the right moment (`land`, `ding`, `whoosh`, `coin`) for the game to play
  sounds on.
- **Exports.** **Spine** (Spine 4.2 skeleton JSON + atlas, for the Spine editor and Spine 4.2 runtimes) and
  **Godot Skeleton2D** (a scene with an `AnimationPlayer`; events arrive as the root's `rig_event` signal). A rig
  over its budget (bones, pictures, atlas pages) gets a warning.
- Not yet: bending meshes (sway of foliage), characters turned from 3D into 2D skeletons.

### Setup

- **Copy a report for a bug report.** Under **What this app can do**: the app's version, the OS, the checklist as
  Setup shows it, which model groups and environments are installed, the torch and Blender versions. It shows the
  text first; no paths, user names, prompts or tokens are in it, and nothing is sent anywhere.

### Fixes

- A file address in the app can no longer point outside the asset's folder through a network or drive path, which
  on Windows could reach out to another computer.
- Licences: a version pulled back from Blender stays restricted when it may hold objects from other versions, and
  an animation made with a clip pack that is not cleared keeps its asset restricted in **Set licence…** too.
- A job whose result arrived just before you cancelled it now ends done, and keeps its version.
- Windows: saving a version's information while the Library reads it is retried instead of failing, and deleting
  an asset or a branch while one of its files is open says it is in use instead of leaving it half moved.

## 0.5.0 (2026-11-17)

Still open on the reference laptop: the finger and animation editor checks (M70 and M69,
[docs/LAPTOP.md](docs/LAPTOP.md) parts 6 and 7).

### Library

- **Folders.** File an asset in a folder and browse the library like a file browser: a tile per folder, buttons
  for each level above the cards, the browser's Back to step out. Folders hold folders (`Props/Crates`). **New
  folder**, **Move to folder…**, **Move out of …** and **Remove folder** (its contents move up one level; nothing
  is deleted). A search looks in every folder and in folder names.
- **Bring in many models at once.** **Import → Many models (a folder)** takes a folder (every model file in it,
  tagged with its subfolders) or a manifest (`effigy-import/1`, or a Parkour `library.json`). **Check** lists
  what will happen before anything is created; the import runs one model at a time with a status per model and a
  **Cancel import** that survives a reload. Importing again skips what is there and re-imports a changed file,
  keeping the tags you gave it since. A manifest item with `"rig": true` keeps its skeleton.
- **The licence of imported assets.** A batch import without a clean licence is restricted and cannot be exported.
  **Set licence…** on a selection, or **Licence of this asset** in an asset's Licences panel, states it afterwards:
  **My own work**, CC0, MIT, Apache-2.0 or **Other licence…** in your own words. The card shows the licence you
  set instead of **Your file**.
- **Several libraries.** Setup → **Library folders** keeps a list of library folders, on other drives too, and
  opens one at a time; a list on the Library page switches between them once there are two.
- **A card's actions are always in view**: Rename, Tags, Move out, Archive and Delete sit under each card instead
  of in a More menu.

### Animation

- **Your own clip packs.** A folder of animation GLBs with a `pack.json` in the models folder's `clips` folder
  joins the ready-made clips, with its own move sets in the **Move set** list. A pack without a clean licence is
  marked restricted: what you animate with it cannot be exported until you state the licence or permission you
  got under Setup → **Clip packs**, which also lifts the characters already animated with it.
- **Duplicate mirrored** (M69): a copy of a clip with left and right swapped, a left-handed swing from a right-handed
  one.
- **Butterworth smoothing** (M69): beside the Gaussian; at the same setting it keeps quick moves larger and a clip's
  ends straight.
- **Move the hips so a locked leg never goes straight** (M69): with foot locks, the hips follow a planted foot just
  enough to keep the knee bent.
- **A character imported with its skeleton** is named as the model to animate. The clip tools and the skeleton
  tools no longer tell you to fit a skeleton it already has.

### Rigging

- **Better fingers** (M70). Fitting a skeleton now renders each hand close up from eight sides and reads its
  finger joints with Google's MediaPipe hand model, where before they came from one full-body picture and were
  often off. Needs the model download in Setup (the pose models).

### Interface

- **A new workspace layout** (M71). Three thin rows above the view, no taller than the old two: the app bar (with the
  Blender group), the step tabs (with the asset's name) and a **tool strip** with the tools of the chosen
  tab. The panel on the right shows the one tool you chose, with a line on what it does; the next one is marked
  with a dot. The **Tools** menu and the folded panel sections are gone. Clean, Simplify, Unwrap and Bake are
  tools of their own.
- **Every tool can be looked at.** A tool that does not fit the shown version has a dashed outline and an **ⓘ**
  mark. Selecting it says what it needs, offers a suitable saved version when there is one, and links to History.
  Only a tool whose input fits shows its run controls.
- **History rows are readable at laptop widths**: the version's name and number take their own full-width row,
  with the row's actions underneath.
- **Blender on every asset page**, 3D or 2D: a status dot, **Open 004** and **Save back** in
  the top bar, and a **Blender** button on each History row.
- **More settings** replaces **Advanced** in the panels that had it.
- **Run any step** is a developer option: turn on **Developer options** in Setup to show it.
- The activity bar is one slim line.

### Blender

- **Blender's own MCP add-on** (free, Blender 5.1 and newer, from Blender Lab) works for **Open in Blender** and
  **Save back**, beside Blender MCP Pro and blender-mcp ([SETUP.md](SETUP.md), step 7).

### Graphics cards

- **RTX 30 series cards run the 3D steps** (issue #16). The bundled GPU kernels are now built for the RTX 30, 40
  and 50 series. A user's RTX 3080 Laptop (16 GB) ran the Fast chain, texture detail and the standing pose;
  Faithful is not measured on an RTX 30 yet. Older cards (RTX 20) are still told and refused for the 3D steps.

### Fixes

- The Animate panel said "No ready-made animations found" when the models folder was one chosen in Setup.
- A very large batch import (about 2,800 models) failed every later model with "Too many open files".

### For agents

- `update_asset` (name, folder, tags, archived) and `move_folder` (rename, move or remove a folder) organise the
  library; `list_assets` takes `folder=` and returns each asset's folder and tags.
- `import_batch` and `batch_status` bring in a folder or a manifest of models.
- `GET /api/clips` names each clip's pack; `GET /api/clip-packs` gives each pack's licence, `restricted` and move
  sets. Only the owner clears a pack. All described in [mcp/SKILL.md](mcp/SKILL.md).

## 0.4.0 (2026-11-06)

### Texture workspace

- **A dedicated Textures task** alongside model and character editing. Inspect each material and map, compare
  versions, overlay UVs, and preview a model, flat map, repeated tile or lit material surface. Edit maps, Upscale,
  Enhance, Create new and Library are top-level workflow tabs.
- **Standalone textures and materials**, with no model required. Start from a colour, generate an image or a
  seamless tile, import maps, or extract a material from a model. The main Library filters models, 2D art and
  textures/materials, with direct material creation, import and batch export.
- **Paint texture maps** with round and square brushes, size, opacity and hardness controls, eraser, colour picker,
  pen pressure, undo/redo and keyboard shortcuts. Zoom with the wheel or buttons, pan with the Hand tool,
  Space-drag or middle-drag, and expand the painter for more room. Save keeps the original resolution and creates
  a new version; failed saves retain the painting for retry.
- **Improve older textures** with AI upscaling, resizing, colour adjustments, detail enhancement and retexturing.
  Atlas upscaling isolates UV islands, while tileable maps use wrapped context. Data maps stay separate from colour
  upscaling; normal-map resizing normalizes vectors and 16-bit height images retain their precision.
- **Reusable material sets** pinned to a source version. Apply a library material to a model using its UV atlas or
  repeating coordinates. Texture changes preserve the original model's geometry, skeleton and animation.
- **Import separate or packed maps**: PNG, JPEG, WebP, TIFF and TGA; glTF/Unreal ORM, Unity HDRP Mask and Unity
  metallic/smoothness packing; OpenGL or DirectX normals. Import a named material from a GLB, including materials
  defined only by colour factors. Native Unity `.mat` and Unreal `.uasset` files need exported maps or a GLB.
- **Export texture packages** with maps, material metadata, credits and licences. Brightness-derived surface maps
  are explicitly labelled estimates. Painting normal maps and 16-bit height maps uses external image replacement
  rather than the browser's 8-bit colour painter.

### Setup and reliability

- Installed feature tiles say **Ready to use**. **Verify installation** explicitly checks local files; complete
  files on an external model drive no longer invoke the downloader just because Hugging Face metadata is absent.
  Shared model groups update together after verification.
- Z-Image-Turbo quantizes its transformer before loading the text encoder, reducing peak host-memory pressure.
  First loads from external drives can still take several minutes; later image generations reuse the resident worker.
- Animation-only GLBs are skipped when rendering model thumbnails, avoiding Blender's "no mesh" startup errors.
- Re-baking automatically retains newer texture edits; an explicit source selector can use the original generated
  volume. Texture controls and previews fit above the activity display, with an expanded painting view available.

### For agents

- MCP tools `inspect_textures`, `texture_map`, `edit_texture`, `extract_material` and `import_texture_set` expose
  texture inspection, import, generation, editing, enhancement, upscaling and material reuse. `list_assets` filters
  by asset kind; texture exports use `profile="textures"`. Image replacement supports externally painted maps.
- All texture operations use versioned jobs and carry source licence/restriction metadata. See
  [the texture guide](docs/howto/work-with-textures.md) and [MCP guide](mcp/SKILL.md).

Live checks on the reference NVIDIA laptop covered standalone and animated-model upscaling, seamless generation
from the external model drive, and preservation of animated geometry in Blender. Generative enhancement and
retexturing reuse the existing AI steps; their new wrappers have regression tests, with broader visual assessment
still ongoing. No new model dependencies were added.

## 0.3.0 (2026-11-05)

M64 to M68 were built in a cloud session without a GPU or Blender; the unit and interface tests pass. On the
reference laptop (RTX 5080, 2026-10-30) so far: connecting clips (M65), the extra detail views (M66) and the arm
clearance (M67) ran on one character. The video checks (M64), painting a part (M68) and the checks in a game
engine have not run yet: [docs/LAPTOP.md](docs/LAPTOP.md) lists what is left.

### Animation

- **Everyone in a video** (M64). A motion made from a video with more than one person says how many it found
  ("2 people at the start of the video; this is person 1"). **Make the other one's motion too** makes the others,
  each its own motion.
- **Hands on the floor** (M64). **Find hand contacts** in the animation editor holds a palm where it rests on the
  floor (a push-up, a crawl), the arm bending to keep it there, the way a foot lock holds a foot.
- **A panning camera** (M64). **Camera: panning** for a video filmed by turning on the spot to follow the person:
  the walker crosses the room instead of walking in place. A camera that also walks (a dolly) is not covered.
- **Connect two clips** (M65). On an animated person, Kimodo makes the motion from the last pose of one clip into
  the first pose of another, with a turn and a distance if you want them, or continues a clip, or leads into one.
  **Put this motion on the model with its clips** adds it next to the clips it connects; in a game it plays
  between the two.
- **Arms kept out of the body** (M67). After an animation is put on a person, the arms open just enough wherever a
  clip would swing the forearms or hands through the body (stout and stylised characters). On by default; untick
  **Keep the arms out of the body** in the Animate panel to keep the clips as they come. The animated model's page
  names the clips that were opened and by how much.

### Textures

- **Texture detail sees more** (M66). Up to three more views where the usual ones see the surface poorly (the top
  of the shoulders, a ledge under a post, hollows), never from above onto the flat top of a wide prop (that
  invented tiles before). No colour is taken from right next to an inner edge any more (an arm in front of the
  body), which removes coloured halos. A run takes about 4 to 6 minutes.
- **Paint a part and redraw it** (M68). In **Texture detail**, **Paint the part to change** on the model, say what
  it should become under **It becomes**, and click **Redraw the painted part**. It is redrawn from every side that
  sees it, and nothing outside the paint changes. **Erase** (or Shift while painting) wipes a stroke that went too
  far; **Clear the paint** starts again; the paint has its own **Strength**.
- **Cleaner normal maps** (this and the three below contributed by @rndmbt in #17). The baked normal map no longer shows facets and breaks at every UV seam: the model now
  carries the tangent frame its map was baked in, so every viewer and engine reads it the same way. The even grain
  all over it is gone too: the generated surface's triangles face random ways, which made the normals it was baked
  from random; they are now read whatever way a triangle faces. Thin parts read their own side, small loose bits
  of the generated surface are skipped, and its faceting is smoothed while creases stay (`hi_denoise`, default 6;
  0 turns it off). Optional: `normal_smooth` (texels, default 0) softens the normals further, without opening the
  seams again.
- **Smooth shading everywhere.** Cleaned, remeshed and unwrapped models were shown with flat facets (their files
  had no normals, or one per quad), and the textured model had a shading crease along every UV seam. Every step
  now writes smooth normals that agree across seams.
- **Less grainy ambient occlusion.** The AO is traced with 256 rays a texel instead of 32 and smoothed over the
  surface (`ao_rays`, `ao_smooth`, default 2 texels; 0 turns it off): 1.3 s instead of 0.4 s at 1024².
- **Rebuild a model as one solid (optional).** Clean leaves a generated model as a hollow double skin (two surfaces
  a tenth of a millimetre apart, joined at its openings), which remeshing and baking then struggle with. Tick
  **Rebuild it as one solid** in Clean (`cleanup`, off by default; up to a minute more) and it comes back as one
  closed solid: cracks closed, the inside filled, the surface smoothed where it is noisy and kept where it is
  creased. The bake then reads its normals from that surface. It suits simple props: fine detail goes (a character's
  face melts) and only the largest part stays (`metrics.cleanup.parts_dropped`).

### Interface

- **Each tool its own block.** Under **Tools**, Face from image, Texture detail, Parts and Sprites are set apart by
  a line, and Texture detail is split into its three tools, each with its own heading: **Refine texture**, **Baked
  shadows** and **Texture paint**.
- **No wrapped rows.** A slider shows its value on the same line; a tool's buttons fill the panel's width, and two
  side by side split it in half (Erase | Clear the paint, Region | Strength in Face from image).

### Install

- **The zip's first run no longer needs Git.** On a computer without it, `run.bat` stopped at the skinning environment. It and most optional features now download pinned archives instead. Still needed: Git for Parallax layers, CMake and a C++ compiler for text to motion ([SETUP.md](SETUP.md), Troubleshooting).

### For agents

- New step parameters, all described in [mcp/SKILL.md](mcp/SKILL.md):
  - `mocap`: `person` and `camera`;
  - `motion`: `from`, `to`, `seconds`, `travel` and `turn`, to connect clips;
  - `anim`: `clearance`;
  - `refine`: `coverage`, and `op: "edit"` with `region`, `prompt` and `strength`;
  - `clean`: `cleanup`;
  - `bake`: `hi_denoise`, `normal_smooth`, `ao_rays` and `ao_smooth`.

## 0.2.0 (2026-10-20)

- **Upscale or redraw a 2D picture at any size** (M61), keeping parts of it unchanged with a mask.
- **Bring your own model** (M62): import a textured model, bake its own textures, then rig and animate it like a
  generated one.
- **IK in the animation editor** (M63): the armature drawn the way Blender draws it, with IK targets and poles to
  drag and pin, saved with the clip.
- **AMD GPU support, the Fast engine only** (contributed by @LukeLikesGit in #9): an AMD Radeon RX 9070 / 9070 XT
  on Windows; `run.bat` recognises the card and installs the AMD (ROCm) environment.
- `run.bat` writes `run.log` next to itself: which GPU it found and, on AMD, the install's output.
- Refreshed README, SETUP, MANUAL and the agent guide.

## 0.1.0 (2026-10-14)

The first public release: a local game-asset pipeline on your own NVIDIA GPU, nothing sent to the cloud.

- 3D from a description or a picture: concepts checked for 3D, an A-pose redraw for characters, a textured model.
- Game-ready in one click: cleaned, simplified, UV-unwrapped, PBR-baked and checked.
- Auto-rig: the skeleton fitted and the skin weights painted.
- Animation: 178 ready-made moves, motion from a sentence or from a video, and an animation editor.
- 2D: sprite sheets from your 3D moves, pixel art with a fixed palette, a pixel editor.
- Export to Godot, Unreal, Unity, the web and 3D printing, each export with its credits and licences.
- Commercial-clean: every model and tool allows commercial use of what it makes.
