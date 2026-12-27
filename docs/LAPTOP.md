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

## 9. Low VRAM (research 19 M73 + M74) and C1 (PR #34), branch `low-vram`

Written on 2026-12-03 on a machine without an NVIDIA GPU and without uv or ruff: nothing below has run, the tests
and ruff included. What it is: IMPLEMENTATION "Flow models off the host" (C1) and "Low VRAM"; PATCHES.md 17-19.

- [ ] **Get it and the checks.** `git fetch origin`, `git switch low-vram`, `uv sync --frozen`,
  `set UV_PROJECT_ENVIRONMENT=.venv-ml` and `uv sync --frozen --group ml`, then:
  ```
  uv run pytest -q
  .venv-ml\Scripts\python -m pytest -q tests\test_engine_patches.py tests\test_trellis2_step.py tests\test_gpu_safeguards.py
  uv run ruff check . && uv run ruff format --check .
  ```
  New: `test_low_vram_decoder_matches_upstream`, `test_explicit_gemm_chunked_matches_the_gather` (CPU), and C1's
  `test_lazy_flow_models_stream_weights_onto_the_gpu_and_drop_them` (GPU).
- [x] **Three inputs.** In the app, Prepare `tests/fixtures/golden/crate.png` and `anvil.png` (the anvil OOMed on
  AMD before patch 18's chunks) and a character (the viking's image). Each run below takes such a prep version's
  folder (`library\<asset>\<NNN_prep>`, holding `image_rgb.png`).
- [x] **How a run is made.** The app closed (no other GPU job), a `cmd` in the repo, one run at a time:
  ```
  set PYTORCH_CUDA_ALLOC_CONF=backend:cudaMallocAsync
  set EFFIGY_MODELS=<the models folder Setup shows>
  set EFFIGY_VRAM_BUDGET_GB=6.7
  set EFFIGY_LOW_VRAM=1
  mkdir scratch\lv\crate-fast-8-on
  .venv-ml\Scripts\python -m steps.trellis2 --in library\<crate>\<NNN_prep> --out scratch\lv\crate-fast-8-on --params @scratch\lv\fast.json
  ```
  `scratch\lv\fast.json` holds `{"weights": "fast", "seed": 7}` (Faithful: `"weights": "faithful"`; at 1536 add
  `"pipeline_type": "1536_cascade"`). `EFFIGY_VRAM_BUDGET_GB` caps torch as the app caps a step on that card
  (`presets.budget_gb`: 6.7 for 8 GB, 10.7 for 12 GB; `set EFFIGY_VRAM_BUDGET_GB=` for the whole card).
  `EFFIGY_LOW_VRAM`: 1 on, 0 off, `decoder` the decoder's part only; unset, the budget decides. The last line
  printed is the result: record `low_vram`, `peak_vram_gb`, `peak_reserved_gb`, `seconds_sample`, `voxels`,
  `faces_hi`, and the whole card's peak from a second window:
  `nvidia-smi --query-gpu=memory.used --format=csv,noheader -lms 500`.
- [x] **Fast on an 8 GB budget**, each of the three inputs, seed 7:
  1. the whole card, `EFFIGY_LOW_VRAM=0`: the baseline (phase0: 8.1 GB allocated, 9.0 reserved);
  2. budget 6.7, `decoder`;
  3. budget 6.7, `1`. **Pass:** no out-of-memory, `peak_reserved_gb` ≤ 6.5, the whole card ≤ 8 GB.
  Then 1 against 3: `voxels` equal, `faces_hi` within 0.1 %, the two `hi.glb` side by side with no new holes or
  dents; `seconds_sample` 3 over 1 is the slowdown an 8 GB card pays. If 3 runs out of memory, the message names
  the allocation: in a conv's neighbour map → M75 next; elsewhere, say where.
- [x] **Faithful** (Pixal3D), the crate and the character: the whole card with `0` and with `1` (does its decode
  drop?); budget 10.7 with `1` (a 12 GB card); at 1536 on the whole card with `1` (does `faithful-hd` fit 16 GB
  now?).
- [x] **Texture** once: the app's Retexture on a UV-mapped version with `EFFIGY_LOW_VRAM=1` set before starting
  the app (`run.bat`): the version's `meta.json` metrics say `low_vram: "on"`; the textures look as without it.
- [x] **C1 on this laptop, the memory:** the app as usual, Fast and Faithful: the step process's memory at load and
  at its peak (C1 measured 7.0 and 7.3 GB on a 4090 desktop). Run through the app's HTTP API, not by hand in the UI.
- [ ] **C1 on this laptop, a cold start:** after a reboot (a cold file cache) the first generate's time against a
  second one. Partly run on 2026-12-27: Fast's first generate took 357 s. Other work on the machine spoiled the rest.
- [ ] **Record** it all in a new `docs/bench/m73-m74.md` (the inputs, the numbers per run, what was seen). The
  next step is M77: the patched peaks into `server/presets.py`, so Setup offers Fast on an 8 GB card.

**Results, 2026-12-04** (`docs/bench/m73-m74.md`):
- **Fast on 8 GB:** passes on the anvil and the character, but not on the crate. With `decoder`, the crate runs out
  of memory, and the message names no allocation. With `1`, it reserves 6.88 GB and puts 9.6 GB on the whole card.
- **The budget** caps what torch allocates, not what it reserves; about 2.7 GB lands on the card outside torch's
  count.
- **Fast's slowdown:** none. The meshes match the baseline within run-to-run noise.
- **Faithful's peak:** 9.2 GB allocated and 12.5 GB reserved, with low VRAM on or off.
- **`faithful-hd`:** allocates 18.7 GB, so it spills past 16 GB.
- **Still open:** Texture, C1, and the full `uv run pytest`. Before M77: the crate's out-of-memory and the memory
  outside torch's count.

**Next run (written 2026-12-06 in the cloud; `low-vram` after `859bfa8`).** The full pytest ran there (CPU: 554
passed, the 12 failures are `main`'s too), so what is left needs this laptop. New since the bench: an out-of-memory
error says where it happened and logs its traceback and the memory at that moment; every trellis2 run's metrics
carry `vram_stages` (per stage: `alloc_gb`, `reserved_gb`, `card_gb` above the start, `outside_gb` = the card's use
torch's pool did not hold), `peak_card_gb` and `peak_outside_gb`. Same recipe as above (app closed, cmd,
`cudaMallocAsync`, seed 7).

- [x] `git pull`, then `.venv-ml\Scripts\python -m pytest -q tests\test_engine_patches.py tests\test_trellis2_step.py
  tests\test_stage_memory.py` (with torch).
- [x] **The crate, `decoder`, budget 6.7** (the run that ran out of memory): the error's last line now ends
  "(at <file>:<line> in <function>)"; the run's log has the traceback and an "OOM memory:" line. Note the function:
  a conv's neighbour map (`flex_gemm`, `neighbor_map`/`_sparse_submanifold_conv_forward`) means M75 next.
- [x] **The crate, `1`, budget 6.7** (the 9.6 GB run): from the result's `vram_stages`, the stage with the largest
  `outside_gb`, its `card_gb` and `reserved_gb`. Then the same on the whole card (`EFFIGY_LOW_VRAM=0`, no budget):
  is the outside part there too (the CUDA context, cuBLAS, the kernels' own buffers) or only under the cap?
- [x] **The anvil, `1`, budget 6.7**, for a passing run's `vram_stages` beside the crate's.
- [x] **Texture** and **C1's memory** as listed above.
- [ ] **C1's cold start** as listed above.
- [x] Results into `docs/bench/m73-m74.md` ("Second run"), then the decision: M75 (the neighbour map on the CPU),
  or an 8 GB budget that subtracts the measured `outside_gb`, or both; M77 after the crate passes.

**Second run results, 2026-12-06** (`docs/bench/m73-m74.md` "Second run"):
- **The crate's out-of-memory:** it's in the shape decoder's mesh step (`fdg_vae.py:103`, o_voxel's
  `flexible_dual_grid_to_mesh`), not a conv's neighbour map. So: no M75.
- **The memory outside torch's count:** it's CuMesh's simplify, unwrap and bake (about 1.5 GB on the crate, also on
  the whole card). It adds up because torch keeps its 6.75 GB pool through that step.
- **Decision for the owner:**
  1. `torch.cuda.empty_cache()` before `_simplify_unwrap`: an estimated 1.5 GB less, about 8.4 GiB on the card.
  2. Then the decoders' mesh step in chunks.
  3. M77 once the crate fits.
- **Texture and C1** are still open (see the third run).

**Third run results, 2026-12-24** (`docs/bench/m73-m74.md` "Third run"):
- **Texture passes:** `low_vram: "on"`, no texel more than 3 of 255 away from the run without it, no time lost. The
  whole card peaked at 5.0 GB.
- **C1's memory:** 6.8 GB for Fast and 7.2 GB for Faithful at the peak (working set), as on the 4090 desktop.
- **Times with the models on the USB hard disk:** Fast 274 s, then 49 s. Faithful 468 s, and its second run samples
  just as slowly, because it reads 20.5 GB from the disk every time.
- **After a restart, 2026-12-27:** Fast's first generate took 357 s, against 274 s without a restart.
- **Still open:** a clean second Fast and Faithful after a restart.
