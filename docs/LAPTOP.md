# Laptop checks: M64 to M70 (built in the cloud, 2026-10-29 to 2026-11-08)

For the agent or the maintainer on the reference laptop. All five milestones were built in a cloud session
without a GPU, Blender, Kimodo's weights, GEM-X or the Tile model. Everything that could run there passed (the unit tests, the Playwright
suite, Kimodo's own skeleton and constraint code on the CPU). Nothing below has run yet. Tick the boxes, record the
numbers, and never tick a check that was not run (IMPLEMENTATION §6).

What each milestone is, and why: IMPLEMENTATION.md, sections M64 to M68 (near the end of §4).

## 0. Get the code

- [ ] All five came in through pull requests #12 (M64, M65), #13 (M66, M67) and #14 (M68), all merged: they are
  on `main`.
  ```
  git switch main
  git pull
  ```
- [ ] No new package, model or venv. Rebuild the UI and restart the app (`run.bat`): step code changed, and a
  resident Kimodo or GEM-X worker would keep the old code until it is evicted.
  ```
  cd ui && npm ci && npm run build && cd ..
  ```
- [ ] The local checks, as CONTRIBUTING.md lists them:
  ```
  uv run pytest -q
  uv run ruff check . && uv run ruff format --check .
  cd ui && npx playwright test
  ```
  Known and not ours: `tests/test_blender_client.py::test_open_starts_blender_when_setup_says_so` can fail in the
  full run and passes alone (order-dependent).

## 1. M65 Connect clips (the transition by Kimodo)

Needs the Setup card **Text to motion** installed. Use the viking, or any person rigged on the 52-joint template,
with an animated version holding `Idle_A` and `Walk` (Character → Ready-made, if it has none).

- [ ] **Check 0, first: Kimodo's C++ corrector.** Kimodo's post-processing needs it, and text-to-motion already
  uses that post-processing. Kimodo's `setup.py` builds it with the package, so this should print nothing:
  ```
  .venv-kimodo\Scripts\python -c "import motion_correction"
  ```
  If it fails, text-to-motion fails too: report it before going on.
- [ ] **Check 1: Idle_A into Walk, and back.**
  1. Open the animated version. Under **Connect two clips** choose From `Idle_A`, To `Walk`, Length 1.5 s, then
     **Make transition**.
  2. The transition's page opens when the job ends (or pick its version), headed **Transition**. Record from its
     version's `meta.json` metrics:
     `seam_cm`, `height_scale`, `generate_seconds`, `encoder_device`.
  3. Click **Put this motion on the model with its clips**. The new animated version must hold `Idle_A`, `Walk`
     and `Idle_A to Walk`.
  4. Measure the seams on our own rig: our joints' mean distance between the transition's first frame and
     `Idle_A`'s last, and its last frame and `Walk`'s first (cm). Use the new animated version's folder (under
     `library/`, or wherever `EFFIGY_LIBRARY` points):
     ```
     uv run python -m steps._connect library/<asset>/<new anim version>/rigged_anim.glb "Idle_A to Walk" Idle_A Walk
     ```
  5. Play the three clips in the viewer: the transition starts on Idle's pose and ends on Walk's, with no limb
     flipping or twisting.
  6. The same for `Walk` into `Idle_A`.

  No pass number exists yet (a threshold comes from these runs). As a guide, not a rule: a few centimetres is what
  Kimodo's soft constraints give; tens of centimetres, or a visible pop, means the inverse retarget is off.
- [ ] **Check 2: one side empty.** From `Idle_A` with To empty makes "After Idle_A". To `Walk` with From empty
  makes "Into Walk". Both generate; the held end's `seam_cm` is recorded (one number each).
- [ ] **Check 3: turn and travel.** `Idle_A` into `Walk` with Turn 90 and Travel 2: Walk starts turned 90° to the
  left, about 2 m ahead of where Idle ended.
- [ ] **Check 4: in a game.** Export the version from check 1 for Godot. In Godot, play `Idle_A`, then the
  transition, then `Walk` (an `AnimationPlayer` queue): no pop at either switch.
- [ ] **Record** the runs in a new `docs/bench/m65.md`: the character, the clips, `seam_cm`, the seam check's
  `from_cm` and `to_cm`, `generate_seconds`, and what you saw.

## 2. M64 Motion from video: the other people, hand contacts, a panning camera

Needs the Setup card **Motion from video** installed.

- [ ] **Check 1: two people in a clip.** Film or pick a clip with two people, head to toe. Make motion from video
  (Best). The motion's page says "2 people at the start of the video; this is person 1". Click **Make the other
  one's motion too**: a second job runs, its `preview.mp4` follows the other person, and both are listed under
  Your motions.
- [ ] **Check 2: hands on the floor.** A push-up or crawl clip, as a motion, put on the viking. Open **Edit
  animation**, then Foot locks, then **Find hand contacts**: the palms lock while they rest on the floor and the
  arms bend to keep them there. Save; the saved clip plays as the preview did.
- [ ] **Check 3: a panning camera.** A phone clip panned to follow someone walking across a room, made twice:
  once with Camera "held still", once "turning on the spot to follow (panning)". In "panning" the walker crosses
  the room; in "held still" they walk in place or curve. Record for both from the mocap versions' metrics:
  `turned_deg`, `foot_slide_mps`, `root_jitter_mm`, `total_seconds`, `peak_vram_gb`, and for "panning" also
  `camera_unread` and `camera_turn_deg`. Doubt this one first: a camera that also walks (a dolly) reads as a turn, so the person drifts.
- [ ] **Record** the numbers in `docs/bench/m34.md`, in an "M64" section.

## 3. M66 Refine sees more: coverage views, no colour next to a depth step

Needs the Setup card **Texture detail** installed (the Tile model). No new download. The chest and a character of
the M43b bench (the pirate, or the viking), each from its `bake` version (or the version M43b's refine had as parent).

- [ ] **Check 1: the defaults.** Run Texture detail on the character's bake with the defaults. From the new refine
  version's `meta.json` metrics record `coverage_views`, `seen_before`, `seen_after`, `views`, `views_planned`,
  `seconds`, `refined`, `seam_delta`. Open `views.png`: the added views are its last pairs (as many as
  `coverage_views`). They should look onto what the side views miss (the shoulders' tops, the hat's brim, between
  the arms and the body), never from below and never into the floor.
- [ ] **Check 2: no halo next to a depth step.** Put the new texture beside the earlier refine of the same parent
  (made before M66): no arm-coloured band on the torso where an arm crosses it in the front and side views, none on
  the legs behind the hands. `refined` may be a little lower than before (texels next to steps are left to the
  other views or kept). Look at the shoulders and the head's top too: seen_after above seen_before should show as
  more redrawn detail there, not as blotches.
- [ ] **Check 3: the chest.** The same on the chest's bake: it is wider than tall, so nothing is added from above
  (in `views_used`, every pitch is 0 or above −15). The lid keeps the input's colour, as before M66 (no invented
  tiles).
- [ ] **Check 4: the cost.** The character again with `coverage` 0 (over MCP:
  `run_step(asset, <bake version>, "refine", {"coverage": 0})`): `views` equals `views_planned` and has no
  `coverage_views`; `seconds` about check 1's minus `coverage_views` × `seconds_per_view`.
- [ ] **Record** it all in a new `docs/bench/m66.md`: the asset, the numbers above, and what you saw in checks 2
  and 3.

## 4. M67 Arm clearance: the arms kept out of the body

No new package or model; it runs inside the `anim` step (the Animate panel's clips, or `run_step anim`).

- [ ] **Check 1: a wide character.** The dwarf, or any stout character on the 52-joint skeleton, animated with
  `Idle_A`, `Walk` and `Jog`. The animated version's page says "Arms opened so the hands clear the body: …" with
  the clips and degrees (from its `meta.json`: `arms_opened`). Play the three: the hands pass beside the hips and
  the belly, not through them; the arms open before they reach the body and close after, without a jerk; a looping
  clip has no jump where it starts over.
- [ ] **Check 2: without it.** The same character with "Keep the arms out of the body" cleared in the Animate
  panel (over MCP: `run_step(asset, <skinned version>, "anim", {"clips": ["Idle_A", "Walk", "Jog"], "clearance":
  false})`): the clips as before M67, for the comparison. The page has no "Arms opened" line.
- [ ] **Check 3: a slim character, and a robed one.** The viking with the same clips: `arms_opened` absent, or a
  few degrees. A character in a robe, a cape or big pauldrons: if its arms open by tens of degrees in every clip,
  the clothing widened the torso (its vertices ride on the spine bones); say so in the bench file.
- [ ] **Check 4: in a game and the editor.** Export check 1's version for Godot: the opened clips play. Open it in
  Edit animation: the clips there are the opened ones, as the viewer plays them.
- [ ] **Record** in a new `docs/bench/m67.md`: the characters, `arms_opened` per clip, any clip with `uncleared`
  frames, and what you saw (a screenshot of a walk with and without, if it shows).

## 5. M68 A painted part of the texture redrawn

Needs the Setup card **Texture detail** (Z-Image comes with it). No new download.

- [ ] **Check 1: the chest's lock.** Open the chest's bake (or refine) version, Tools, Texture detail. Type "a gold
  lion's-head lock" under **It becomes**, click **Paint the part to change** and paint over the lock (drag on it;
  Shift erases; turn the view by dragging beside the model, or stop painting to turn it freely). Click **Redraw
  the painted part**. The new version's page says how many views drew it and how much they saw. In the viewer, the
  lock is the new one from every side that sees it; compare with the version before it in History: nothing else
  changed (its `meta.json`: `changed_outside` 0).
- [ ] **Check 2: a belt all round.** On a character, paint its belt all the way round (turn the model as you go),
  "a red leather belt with a brass buckle": the back of the belt changes too. Record `views`, `region_seen`,
  `region_seen_planned`.
- [ ] **Check 3: less strength.** Check 1 again with Texture paint's Strength slider at 0.5: the lock keeps more of its old
  shape.
- [ ] **Check 4: the cost.** From check 1 and 2 record `seconds`, `seconds_per_view`, `peak_vram_gb`.
- [ ] **Record** in a new `docs/bench/m68.md`: the assets, the prompts, the numbers, and a before | after picture.

## 6. M70 Fingers from close-up renders of each hand

- [ ] `python -m tools.download_models pose` (the hand model, 7.8 MB) and `uv sync` in `.venv-ml` (mediapipe).
- [ ] Fit a skeleton (Character → Fit a skeleton) on the M22 bench characters, or at least the viking, the runner,
  the hiker and the farmer. Each version's `markers.json` says per hand `hands_by`: `mediapipe`, `dwpose` or
  `proportions`, and `hand_views` how many of the 8 views saw it.
- [ ] Skin and animate two of them: the fingers run along the fingers, no palm faces up.
- [ ] Record in a new `docs/bench/m70.md`: per character `hands_by`, and the fit's time against M22's.

## 7. M69 Animation editor: mirroring, Butterworth, hips for locked legs

- [ ] Edit animation on the viking: **Duplicate mirrored** on `Walk` and on a video motion; play the copies: the same
  move on the other side, feet on the floor. Save; export for Godot: the mirrored clips play there.
- [ ] A video motion's Smoothing at the same setting with Filter **Gaussian**, then **Butterworth**: quick gestures
  stay larger with Butterworth, the jitter gone in both.
- [ ] Find foot contacts on a walk, tick **Move the hips so a locked leg never goes straight**: no knee snaps straight.

## 8. When done

- Commit the bench files and this file's ticks on a branch of your own, and open a pull request; the template fills
  itself in. Put the measured numbers in the PR's Measurements line.
- A failure with a small fix: fix it on that branch, one milestone per PR (IMPLEMENTATION §0 and §7). Anything
  larger: describe it (the job list at the bottom of the app shows the error, the `run.bat` window has more) and stop.
- After all five pass: tick the acceptance in IMPLEMENTATION M64 to M68, update HANDOVER §1 and §2, and move
  this file to `docs/archive/`.

## 10. The 2D workflow (research 20 and 21), branch `sp4-sequences`

Written on 2026-12-03 on a machine without an NVIDIA GPU and without uv, ruff or npm: the CPU tests of the 2D steps
ran there with the system Python (numpy, Pillow, pytest; trimesh and scipy stubbed), nothing else did.
`sp4-sequences` holds every 2D branch below it, one stack from `plan-2d`: `2d-journey`, `2d-collision`, `2d-atlas`,
`sp1-rig2d`, `2d-tileset`, `sp2-clips`, `2d-nineslice`, `sp2-shine`, `sp2-stack`, `2d-kits`, `sp3-backgrounds`,
`sp4-effects`. What each one built:
IMPLEMENTATION "The 2D track".

- [x] `git switch sp4-sequences`, `uv run ruff format .` (much of it was written without the formatter),
  `uv run ruff check .`; commit the formatting.
- [x] `uv run pytest tests/test_atlas.py tests/test_export_2d.py tests/test_tileset.py tests/test_rig2d.py
  tests/test_nineslice.py tests/test_kits.py tests/test_brief.py tests/test_mcp_server.py`, then the whole suite.
- [x] The Godot harness with the shine too (OpenCV is there): `EFFIGY_GODOT=<your Godot 4 binary> uv run pytest
  tests/test_godot_rig.py` (it ran on the WSL laptop without the shine: Godot 4.8 beta 3, headless).
- [x] `ui/`: the build and the Playwright smoke tests (the 2D stages, the atlas, the nine-slice panel, the kit, the
  win effect).
- [ ] A kit: New asset → A 2D picture or sprite → A set drawn alike, three icons with pixel art on: three assets in
  the folder, drawn alike; select them in the Library and pack one atlas.
- [x] A UI panel: a picture of kind UI panel, then Parts → Nine-slice panel: the magenta lines on the border's inner
  edge; export godot-2d: in Godot the NinePatchRect keeps its corners when resized; the StyleBoxTexture on a Button.
- [ ] Two seamless tiles → Tile transitions → export godot-2d: paint in terrain mode.
- [ ] Godot 4 (godot-skeleton2d): a symbol playing win and shine (the band only inside the outline: a Polygon2D with
  clip_children and a RemoteTransform2D), a stack of letters, a background from layers (ambient: no edge shows).
  Spine 4.2: Import Data of the spine export, the shine's clipping.
- [ ] Win effects: New asset → 2D → A win effect (rays and a star burst), and a symbol with win, pop, rays and burst.
  Godot: rays turn without a jump at the loop, the burst's stars fly and fade; connect the root's `rig_event` signal
  to a `print` and play win: `ding` at 0.25 s. Spine: the events under Events, on the clips' timelines; rays on
  track 1 under win on track 0.
- [ ] Sequences: a symbol with sparkle (the twinkles out of step), and a pixel-art flame drawn as frames (Pixelize or
  the pixel editor, 6-8 frames) → Skeletal clips: the body plays the frames while idle and win move it. Spine 4.2:
  the sparkles and the flame are sequence attachments (Import Data finds sparkle_00..07, body_00..); Godot: the
  frames change on time.
- [x] What fails goes into its milestone's note in IMPLEMENTATION "The 2D track".

**Results, 2026-12-04 (the laptop, Godot 4.7.1, the GPU busy elsewhere: CPU steps only).** Format and lint: 18 files
formatted, 4 lint fixes. pytest: 608 passed (3 torch-only tests fail in the base venv, as on main). Godot harness 2 of 2.
Playwright 127 of 127, after fixing: the nine-slice and skeletal forms sent `key: "image_0"` for a version without it
(the step refused it), the MCP labels of the four new steps, three stale tests. In the app, with uploaded pictures:
nine-slice (margins 21 px on a 256 px panel; Godot: corners kept from 580 x 120 down to 50 x 50, the StyleBox on a
Button), a win effect (rays, star burst), a symbol with eight clips (shine inside the outline, `ding` at 0.24 s on
win, the rays' loop seamless: 30 degrees, one ray spacing, over 2 s), a stack of letters (each in turn), a pixel flame
of 6 frames from the pixel editor (Godot: a frame every 0.1 s; Spine 4.2 JSON: sequence attachments body and
sparkle), an atlas of two sheets (trimmed frames keep their 16 x 24 through AtlasTexture margins). Also fixed: Finish
described a sprite sheet for a panel or tileset, and named a rig export by its raw id. Open: the kit, tile
transitions and a background from layers (need Z-Image or MoGe on the GPU); Spine's Import Data (no Spine editor
here). Notes: idle (2 s) is not a whole number of the flame's 0.6 s cycle, so its frames restart at the loop; Godot
warns about each leaf Bone2D's length (cosmetic).

**GPU session: what is left before `sp4-sequences` merges (written 2026-12-06).** Everything on the CPU side
passed on 2026-12-04 (above). These need the GPU free (no bench or generation running), Z-Image and MoGe installed
(Setup), Godot 4.7.1, and for item 5 the Spine 4.2 editor. Record each result under its item here, failures in the
milestone's note in IMPLEMENTATION "The 2D track".

1. [x] **A kit (2D-7 part 2).** New asset → A 2D picture or sprite → **A set drawn alike**: subjects `sword`,
   `shield`, `potion` (one a line), kind icon, folder `kit-test`, pixel art on (PICO-8). Pass: the progress shows
   each subject in turn; three assets in `kit-test`, tagged `kit`, drawn alike (same outline, light and palette).
   Optional: Stop during the second, the third is not started. Then in the Library select the three → batch
   export → **one atlas** (2D-3 part 3): one page PNG with the three sprites; in Godot each `AtlasTexture` shows its
   sprite, nothing cut off.
   - **Result, 2026-12-06: passes.**
     - **The kit:** the progress showed "0 of 3", "1 of 3" and so on. The first picture took 7.5 min (Z-Image
       read from the USB disk; since then a copy on D:), the next two about 15 s each. Three assets in `kit-test`, tagged `kit`,
       drawn alike: flat line icons, same line weight, no shading. The sword came out light-on-dark, the shield
       and potion dark.
     - **The atlas:** one page, `kit_0.png`. In Godot each `AtlasTexture` with its margin puts back the pixelized
       picture pixel for pixel; nothing is cut off.
     - **Fixed (`efbec27`):** every SpriteFrames after the first declared the earlier `.tres` files as page
       textures.
     - **Not tried:** Stop during the second picture.
2. [ ] **Tile transitions (2D-5).** Two seamless tiles: Picture → Tiles, `grass` and `dirt` (two assets, or two
   versions of one). On the grass tile: Parts → **Tile transitions**, other = the dirt tile, names `grass` `dirt`.
   Pass: `report.json` `pass` true (`joint_ratio` ≤ 1.1), the 4 × 4 preview with no hard seam where the terrains
   meet. Export `godot-2d` → Godot: the `TileSet`'s terrain set (Match Corners, two terrains); paint a
   `TileMapLayer` in terrain mode: the right transition tile appears at every corner.
   - **Result, 2026-12-06: fails in Godot; the rest passes.**
     - **The tiles and transitions pass:** grass and dirt are two versions of one asset (seam ratio 0.82 and
       0.65). The transitions have `pass` true and `joint_ratio` 0.925, and the preview shows no hard seam.
     - **The TileSet is right:** Match Corners, `grass` and `dirt`, and the corners agree with `tileset.json`.
     - **The painter doesn't pick the right tile at every corner:** a dirt rectangle painted into grass gets a wavy
       edge, and an irregular patch 4 corners that disagree (hard square cuts). See IMPLEMENTATION 2D-5. Open: a
       decision on the tiles' own terrain.
     - **Fixed (`efbec27`):** the export's done panel gave a sprite sheet's next step for a tileset.
3. [x] **An animated background from layers (SP3).** A wide picture (a landscape for a reel background) → Layers
   (count 3-4) → on the layers version **Animated background** (`rig2d` kind background, clip `ambient`). Pass:
   the preview's 8 s loop never shows a layer's edge and doesn't jump at the loop. Export `godot-skeleton2d`:
   Godot plays `ambient` looping, no edge at any moment; the README lists the layers' scroll scales.
   - **Result, 2026-12-06: passes.**
     - **The inputs:** a 1920 × 1088 dusk landscape, then 4 layers (scroll scales 0.05, 0.064, 0.53, 1).
     - **The rig:** each layer is over-scaled by twice its largest drift. `ambient` starts and ends on the same key
       with an ease, so no edge shows and nothing jumps at the loop.
     - **Godot:** the scene plays on its own and loops. Sampled for 9 s in real time on magenta, no frame shows
       an edge.
     - **The budget warns** "pages 4 of 2": each full-size layer takes its own 2048 page.
     - **Fixed (`6148d80`):** the rig exports' README didn't give the scroll scales.
4. [x] **The same background in `spine`** and, from the CPU session's assets, any export not opened yet in Godot.
   - **Result, 2026-12-06:** the Spine export is well formed: 4.2, the four layer bones and slots, `ambient` on
     all four, the parts in `images/`. Every rig from the CPU session (gem, flame, letters, rays) and the atlas
     and panel had been opened in Godot on 2026-12-04.
5. [ ] **Spine 4.2 Import Data** of four exports (`spine/<asset>.json`): the symbol with `shine` (the band only
   inside the outline: clipping), the win effect (`rays` + `burst`; the events `ding`, `coin` under Events and on
   the clips' timelines), the pixel flame (sequence attachments `body_00`…, playing while idle and win move it),
   and the background. Pass: no import warnings, every clip plays as Effigy's preview did. Without the editor here:
   leave unchecked, it is the only item that can wait for after the merge.
6. [ ] **Then merge.** On `sp4-sequences`: `uv run pytest -q`, `npm run build` and the Playwright suite in `ui/`
   once more, `uv run ruff check .`. If green, merge `sp4-sequences` into `main` (it holds the whole stack, one
   merge). The last line of this part: the date and what was merged.
   - **Checks, 2026-12-06** (at `6148d80`, before this note):
     - `uv run ruff check .` and `ruff format --check`: clean.
     - `uv run pytest -q`: 608 passed, 39 skipped, 3 failed. The failures are
       `test_blender_ops::test_solid_cleanup_fills_a_hollow_double_skin` and
       `test_solid_cleanup_counts_the_parts_it_drops`, and `test_mesh_checks::test_denoise_surface_smooths_noise_keeps_a_crease`.
       The branch changes none of that code, so they fail on `main` too.
     - `npm run build`: OK. Playwright: 127 passed.
     - **The merge itself is the owner's** (main's ruleset).
