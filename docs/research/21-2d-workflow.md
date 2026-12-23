# 21. The 2D studio as a workflow of its own: gaps, tooling, roadmap

Status: proposal, 2026-12-03. Built (IMPLEMENTATION "The 2D track"; the UI and the GPU parts not run yet): 2D-1
the stages (`2d-journey`), 2D-2 the collision (`2d-collision`), 2D-3 the packer and the set's export, API, MCP and
the Library's dialog (`2d-atlas`); research 20 SP1, the skeletal core (`sp1-rig2d`), and SP2's clip library
(`sp2-clips`); 2D-5's Match Corners tilesets, the border cut along a field (`2d-tileset`; drawing it again by
Z-Image to come); 2D-7's nine-slice UI panels (`2d-nineslice`) and kits, N subjects drawn alike into a folder (`2d-kits`). Their CPU tests ran with the
system Python. The owner, 2026-12-03: "in the 2d area we can plug in more toolings
and almost make it a full separate workflow, as it is with 3d right now". Builds on research 15 (the 2D track,
built as M50–M57 and M61) and research 20 (skeletal animation, Spine and Godot `Skeleton2D`, a proposal on the same
branch). The milestones are named **2D-1 … 2D-8** here and get their M numbers when each one starts (M72 is the
Blender unwrapper, M73–M77 research 19's low-VRAM plan).

## 1. Bottom line

- **Today** the 2D side is a row of good tools beside the 3D workflow: still pictures (`concepts` op `image`, the
  2D styles), pixel art (`pixelize`: grid, palette, outline, dither), frames from a 3D character (`sprites`),
  parallax layers from one picture (`depth` → `layers`), a seamless tile (`concepts` op `tile`), an in-app pixel
  editor with frames and tags, redraw/upscale (`redraw`), and three engine formats (`godot-2d`, `unreal-2d`,
  `aseprite`).
- **What the 3D side has and 2D does not** is a guided journey from a reference to a finished, game-ready asset:
  every stage between "a picture" and "drop it in the engine" (parts, material, motion, the game's data, checks).
  2D misses five things:
  1. **The journey itself**: the 2D task row (Picture, Pixelize, Layers, Tiles, Edit, Finish) names tools, not
     stages; a tile and a character take the same row.
  2. **Game data**: a sprite leaves Effigy without a trimmed frame, a pivot, a collision shape or 9-slice
     margins; the engine's user draws them by hand.
  3. **Material**: no normal maps, so no 2D lighting (research 15 §5.9 parked it "until 2D lighting is wanted";
     its note that `sprites` has a `normal_maps` param is wrong: the step has none).
  4. **Sets**: every export is one asset; a game ships atlases of many, tilesets whose tiles meet (terrain
     transitions), icon and UI kits in one style.
  5. **Motion beyond frames**: research 20 (skeletal clips, Spine and Godot) is the plan; in-betweens for rendered
     frames are not.
- **Proposal**: the 2D journey as six stages, like the 3D one: **Picture → Clean → Parts → Material → Animate →
  Finish** (§3), and eight milestones (§5) that fill it, nearly all with what is already installed (Pillow,
  OpenCV, MoGe-3, Blender, Z-Image, Godot for tests). One new model, optional: RIFE 4.26 (MIT) for in-betweens.
  No video model, no external editor, no new 2D generator (research 15 §1 stays).
- **Order** (decided 2026-12-03, §6; each one PR): 2D-1 the journey → 2D-2 collision → 2D-3 atlas of a set →
  research 20's SP0 and SP1 → 2D-5 tilesets with transitions → SP2–SP5 → 2D-6 in-betweens → 2D-7 icon and UI
  kits → later: 2D-4 normal maps (the owner: 2D lighting later), 2D-8 VFX flipbooks (evidence-gated). About 30–45
  working days besides research 20's 35–50. Until 2D-4 the row has five stages (no Material).

## 2. Today, side by side

| 3D stage | What it does there | 2D today | Gap |
|---|---|---|---|
| Reference | brief by category, canon A-pose, the picture | Picture: `concepts` op `image`, upload, 2D styles, `brief`'s 2D categories (picture, wallpaper, background, portrait, icon, item, tile) | no `ui` category (2D-7) |
| Generate | image → model (Fast, Faithful) | (Picture is the generation) | – |
| Prepare | clean, remesh, UV, bake: game-ready geometry | Pixelize (palette, grid), Redraw (upscale) | no trim to the content, no pivot, no one place for "make it clean" |
| Textures | bake, refine, project, the texture workspace | – | **no material**: normal, emission, specular masks for 2D lights |
| Character | rig, skin, clips, motion, mocap, edit, connect | Sprites from 3D (frames), the editor's frames | **no skeletal 2D** (research 20), no in-betweens, no 2D clip library |
| Finish | validate (budgets, checks), export per engine | 2D checklist, `godot-2d`, `unreal-2d`, `aseprite` | **no collision, 9-slice, atlas of a set, TileSet terrains, CanvasTexture** |

## 3. The proposed 2D journey

The task row of a 2D asset (`ui/src/workflow.ts` `TASKS_2D`, `taskOf`), each stage with the steps it holds;
existing ones plain, new ones bold with their milestone.

| Stage | Needs | Holds |
|---|---|---|
| **Picture** | a picture or a description | `concepts` op `image`, upload, `brief`'s 2D categories (and **`ui`, 2D-7**) |
| **Clean** | a picture | cut-out (`prep`'s BiRefNet; `concepts` `cutout`), `redraw` (upscale, redraw), `pixelize` (palette, grid, outline, dither), **trim and pivot (2D-2)** |
| **Parts** | a cut-out picture | `depth` → `layers` (parallax bands), **parts by alpha islands and painted masks (research 20 SP2)**, `concepts` op `tile` and **tilesets with transitions (2D-5)** |
| **Material** | a cut-out picture or frames | **normal map (2D-4)**: from a 3D render exact (Blender's normal pass), from a picture by depth (MoGe-3), from pixel art by a bevel of its alpha; **emission mask** painted in the editor |
| **Animate** | frames, parts or a 3D character | `sprites` from 3D, the editor's frames and tags, **skeletal clips (research 20)**, **in-betweens (2D-6)** |
| **Finish** | anything above | 2D `validate`, `export` (`godot-2d`, `unreal-2d`, `aseprite`), **collision and pivot in the exports (2D-2)**, **atlas of a set (2D-3)**, **CanvasTexture with the normal map (2D-4)**, **TileSet terrains (2D-5)**, **9-slice (2D-7)**, `spine` and `godot-skeleton2d` (research 20) |

A **set** is a library folder (0.5.0's folders): the set-wide exports (2D-3's atlas, 2D-5's tileset, 2D-7's kits)
run on a folder, as batch import does.

## 4. Tooling

| Tool | Used for | Licence | New? |
|---|---|---|---|
| OpenCV (`opencv-python-headless`) | contours → collision polygons (`findContours`, `approxPolyDP`), the alpha's distance transform → a pixel-art bevel, connected components → parts by alpha islands | Apache-2.0 | installed |
| MoGe-3 ViT-g (`.venv-moge`, M55) | depth of a painted picture → its normal map | MIT | installed |
| Blender 5.2 (`blender_ops/`, GPL in its own process) | the normal (and emission) pass of `sprites`; 2D-8's smoke and fire simulations | GPL, separate process | installed |
| Z-Image-Turbo + its inpaint (M50, M54) | tileset transitions, icon and UI kits | Apache-2.0 | installed |
| Godot 4.7.1 headless (research 20 SP1) | the tests: every Godot export imported, instanced and checked | MIT | dev/test only |
| Practical-RIFE 4.26 | in-betweens for rendered frames (never pixel art) | MIT (code and weights, research 15 §4.3) | **new model** (2D-6) |
| our MaxRects packer | atlases (2D-3, research 20's Spine atlas: one packer) | ours | – |

Not taken: TexturePacker and SpriteIlluminator (commercial), Laigter (GPL desktop app: an external editor, never),
potrace (GPL), SAM/SAM 2 for parts (Apache-2.0, but 1–2.5 GB more: only if alpha islands and painted masks fall
short), vtracer for vector icons (MIT, but Rust: the owner, 2026-12-03, "make sure to not run any rust related
apps"; open whether that was for one machine, §6), video models (research 15 §5.7).

## 5. Milestones

### 2D-1 The journey (1–2 days)

- `TASKS_2D` becomes Picture, Clean, Parts, Animate, Finish (Material joins with 2D-4); the 2D tools move with
  it (Pictures → Picture; Upscale or redraw, Pixelize, Recolour → Clean; Layers, Tiles → Parts; Animate it, Edit
  the pixels → Animate; Check and export → Finish), and `taskOf` puts each version where its tool is (`redraw` and
  `pixelize` → Clean, its op `edit` → Animate, `depth`/`layers`/`concepts` op `tile` → Parts, `sprites` →
  Animate). As built 2026-12-03 (`2d-journey`); the smoke tests' stage names follow, not run here.
- (`brief` has its 2D categories already: picture, wallpaper, background, portrait, icon, item, tile; this note
  said otherwise until 2026-12-03.)
- Tests: the Playwright smoke's 2D tests, their stage names.

### 2D-2 Trim, pivot and collision (2–3 days)

- Every 2D export (and a `pixelize` param for the sheet itself): frames trimmed to their content with the trim
  offsets kept, a pivot (bottom-centre for a character or prop, centre for an icon; a point painted in the editor
  overrides), a collision polygon from the alpha (OpenCV contour, Douglas–Peucker to a pixel tolerance, convex
  pieces where the engine wants them, a vertex budget).
- `godot-2d`: the pivot as the sprite's `offset`, a `CollisionPolygon2D` under an `Area2D` (or the polygon in the
  `.tres` for the user's own body); `unreal-2d`: the pivot in Paper2D's json, the polygon in a json beside it
  (Paper2D builds its own collision from the alpha on import); `report.json` and the 2D checklist: polygon vertices,
  convex pieces, trim saved.
- Tests: the polygon of a drawn shape (a disc, an L) within a pixel of it; a hole kept or dropped by a param;
  Godot imports the scene (research 20's harness, or `docs/bench/engine-import.md` by hand until it exists).

### 2D-3 Atlas of a set (3–4 days)

- `export` on a library folder (or a list of versions): every 2D asset's frames packed into power-of-two pages
  (MaxRects, rotation off, padding and edge bleed against filtering seams), Godot `AtlasTexture`s and per-asset
  `SpriteFrames` pointing into the pages, Paper2D's sprite sheet json, a plain json; the same packer is research
  20's Spine atlas.
- Tests: no overlap, every frame inside a page, the bleed's pixels equal the frame's edge; a round trip (cut the
  pages back into frames: equal).

### 2D-4 Normal maps (4–6 days)

- **From 3D** (`sprites`): Blender's normal pass per frame, in the sprite's own view frame (tangent space as a 2D
  engine reads it: +X right, +Y up, +Z toward the camera), written as `normal` frames and a `normal` sheet beside
  the colour; pixel-art sprites: the same pass at the low resolution, nearest.
- **From a picture**: MoGe-3's depth (the `depth` step) → normals by finite differences, smoothed inside the cut-out,
  the edge bent outward; **from pixel art with no depth**: a bevel from the alpha's distance transform (a radius in
  pixels) and the light/dark of the picture as a weak height (Laigter's idea, our code).
- `godot-2d`: a `CanvasTexture` (diffuse + normal, specular shininess) for the sprite; `unreal-2d`: the normal sheet
  beside the colour (a normal-mapped Paper2D material is the user's).
- Tests: a rendered sphere's normals within a few degrees of the true ones; a flat region (0, 0, 1); the bevel
  of a disc points outward all round; the sheet's frames line up with the colour sheet's.
- Owner: a lit scene in Godot with a moving `PointLight2D`.

### Research 20 SP0 and SP1 here (8–12 days)

As research 20 plans them (`rig2d.json`, Spine and Godot exporters, the headless Godot harness, the preview),
after 2D-3 so its atlas is 2D-3's packer, and its first symbol takes 2D-2's pivot.

### 2D-5 Tilesets with transitions (5–8 days)

- From two seamless tiles of one style (grass, dirt), or one and "empty": the transition tiles of a Godot terrain
  set, drawn by Z-Image's inpaint over a mask of each tile's shape (the M54 mend: colours matched, feathered,
  rolled), in one of Godot's terrain modes: **Match Corners and Sides** (the 47-tile "blob"), **Match Corners**
  (16), or **Match Sides** (16).
- `godot-2d`: a `TileSet` with the atlas and every tile's terrain peering bits set, so a `TileMapLayer` paints with
  it at once; `unreal-2d`: the atlas and a json of which tile is which.
- Tests: the peering bits of every tile against the mode's table; every shared edge's `seam_ratio` ≤ 1.1 (M54's
  measure) between the tiles that meet there.
- Owner: a painted map in Godot; the look of the transitions on two or three pairs.

### Research 20 SP2–SP5

As planned there; SP2's parts (alpha islands, painted masks) are the Parts stage's.

### 2D-6 In-betweens (1–2 days, after SP1)

- `sprites` (and the editor's frames when they are not pixel art) param `inbetween` 1 or 3: RIFE 4.26 makes the
  frames between each pair, the cut-out's alpha kept through it; durations halved or quartered so the clip keeps
  its length; never on pixel art (it blurs; the editor says so).
- Licence row in `licenses.yaml`; the model in a Setup group (small).
- Tests: a translating disc's in-between at the midpoint within a pixel; the clip's total duration unchanged.

### 2D-7 Icon and UI kits (4–6 days)

- `brief` categories `icon` and `ui` (2D-1) and a set run: N subjects with one seed, style, palette and size,
  each cut out, into one folder; 2D-3 packs them.
- UI pieces: 9-slice margins found from the picture (the widest middle bands whose rows and columns repeat), the
  user moves them in the editor; `godot-2d` writes a `NinePatchRect` scene and a `StyleBoxTexture`.
- Tests: the margins of a drawn frame found exactly; a 9-slice drawn at three sizes keeps its corners.
- Owner: a menu built from a kit.

### 2D-8 VFX flipbooks (spike 2–3 days, then decide)

- Smoke, fire, dust and splashes as looping flipbooks, rendered from Blender's own fluid simulation (in Blender's
  process, `blender_ops/`, GPL boundary kept) or from procedural noise in numpy; additive or alpha, packed by 2D-3.
  Not a video model (research 15 §5.7). Spike: two effects judged by the owner before any build.

## 6. Decisions for the owner

1. **The stages** Picture, Clean, Parts, Material, Animate, Finish: right names and cut?
2. **Order**: 2D-1 → 2D-2 → 2D-3 → 2D-4 → SP0/SP1 → 2D-5 → SP2–SP5 → 2D-6 → 2D-7 → 2D-8 as recommended, or
   skeletal animation (research 20) first?
3. **2D lighting**: wanted in your games (2D-4), or later?
4. **Tilesets**: which Godot terrain mode first (47-tile blob, or 16 corners, or 16 sides)?
5. **RIFE** in-betweens (one small MIT model): yes?
6. **Rust**: was "no rust related apps" for that laptop only, or a rule for Effigy (vtracer for vector icons)?
7. Research 20's own questions (§10 there: the Spine version and runtime, premultiplied alpha, page size,
   resolutions, clip names) are still open.

**Decided (2026-12-03):** the owner: 3, later; 6, no Rust on that machine only (vtracer stays possible for
Effigy, run elsewhere); the rest "use your best pick", so: 1, the stages as above, five until 2D-4; 2, the order
in §1 (2D-4 later); 4, **Match Corners** (16 tiles) first, the 47-tile blob after; 5, yes, RIFE for rendered
frames only; 7, research 20 §10's answers recorded there.

## Sources

- Effigy: research 15 (§1, §4.3, §5.9, §8), research 20, IMPLEMENTATION "The 2D track", `ui/src/workflow.ts`
  (`TASKS_2D`, `taskOf`), `steps/_engine2d.py`, `steps/export.py` (`PROFILES_2D`), `steps/brief.py`.
- Godot 4 docs: `CanvasTexture`, `CollisionPolygon2D`, `NinePatchRect`, `StyleBoxTexture`, `TileSet` terrains
  (Match Corners and Sides, Match Corners, Match Sides), `AtlasTexture`: https://docs.godotengine.org/en/stable/
- OpenCV: `findContours`, `approxPolyDP`, `distanceTransform`, `connectedComponentsWithStats`.
- Practical-RIFE: https://github.com/hzwer/Practical-RIFE (licence per research 15 §4.3, re-read before 2D-6).
