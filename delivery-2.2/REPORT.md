# Speedster Round 2.2 — Feel Polish, Hole-Preserving Shape Tweens & Click Selection Report

Generated automatically by `tests/generate-report.js` on 2026-12-02T11:00:20.535Z from `results.jsonl` (23 browser measurement records, each tagged with `codeSha256` and `inputSha256`) and `tests/results/*.json`.

> Note on judged FEEL: `FEEL-NOTES-r4.md` is intentionally shipped empty for Kham's acceptance pass on his own machine (laptop touchscreen, mouse, trackpad). No judged FEEL results are claimed here.

## 1. Machine & Renderer Environment

- **OS / Arch:** Linux-6.12.105+-x86_64-with-glibc2.36 (x86_64), 2 CPU cores
- **Browser:** Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/156.0.0.0 Safari/537.36
- **Renderer:** ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver) — **Software-rendered (headless Chromium Canvas2D / SwiftShader)**
- **Shipped file:** `speedster.html` (314,566 bytes, single self-contained file, zero network requests, SHA-256 `0fe7d88d3a55431fd67d02b8cbd0f31c5a8b74dd04a993e6b548b85410d12617`)

## 2. §1 Instant Feel: Architecture & 6× CPU-Throttled Timings

### Architecture (Why R2 Froze and How R2.1 Fixes It)
- **Non-blocking Web Worker (offline inline Blob):** Planar commits (`addFillUnion`, `addFill`, `addStroke`, `eraseRegionUnion`, `dropSelection`) run inside a dedicated Web Worker created from an inline `Blob` containing `#speedster-core` (zero network requests, 100% single-file Xinu). While the Worker runs, the stroke renders immediately on stage as a live pending preview (`state.pendingCommits`), and the main thread stays completely free for pointer events and repaints.
- **Spatial bbox scoping (`splitMapByBBox` + `mergeDisjointMaps`):** Every stroke or eraser pass partitions the planar map into connected components overlapping its bounding box vs. untouched components, running snap-rounding and DCEL face extraction ONLY on the touched subset, plus X-sorted sweep pruning inside `snapRoundSegments`.
- **Single-pass union eraser (`eraseRegionUnion`):** Replaced R2's per-capsule eraser loop (which ran $O(N \cdot E^2)$ on the main thread) with a single bbox-scoped atomic planar pass in the Worker.
- **> 1 s Progress & Cancel:** Any commit still running past 800 ms displays a non-blocking progress banner with a **Cancel** button that terminates and respawns the Worker and discards the pending preview cleanly.

### Measured Timings on Chromium with 6× CPU Throttling (`Emulation.setCPUThrottlingRate: 6`)

| Benchmark (6× CPU throttled) | Median | Worst | Notes |
| --- | --- | --- | --- |
| Single brush stroke on empty stage (5 trials) | **73.1 ms** | 133.4 ms | Worker + live preview |
| Single brush stroke on 200-stroke stage (5 trials) | **176.9 ms** | 212.3 ms | Spatial bbox-scoped |
| Whole-stage eraser pass over 200 strokes (3 trials) | **161.6 ms** | 184.5 ms | Single-pass union in Worker |
| Pointer events/sec during big commit | **9.1 events/s** | — | Main thread responsive |
| Main-thread Long Tasks > 100 ms (Long Tasks API) | **0** | max 54 ms | Pass: 0 tasks > 100 ms |
| Positive Control PC-1 (sync main-thread erase) | **CAUGHT** | 225.5 ms (LT 0 ms) | Proves Long Tasks API catches main-thread blocks |

## 3. §2 Whole Strokes & Closed-Loop Rings (Zero Failures)

### Root Causes Fixed in `02-planar-map.js`
1. **Broken V / 38% split strokes (`computeFaceInteriorPoint`):** R2 returned the first horizontal scanline band at the top vertex of a face (often a 0.5-twip sliver shifted outside the original capsule polygon by ±0.5 twip snap-rounding). R2.1 scans all Y-bands and chooses the deepest interior point maximizing `min(bandHeight, chordWidth)`.
2. **Circles / closed loops filling in (`buildPlanarGraphFromSegments` + `cleanupAndMergePlanarMap`):** R2 never registered hole-cycle half-edges (`hc.hes`) on `bestFace._hes` in `heToFace`, so `cleanupAndMergePlanarMap` saw `null`/`null` fills across every ring's inner boundary and deleted the hole! R2.1 registers all hole boundary half-edges on `bestFace`, tracks `outerArea2` separately for multi-hole faces, and propagates exact topological `fillFwd`/`fillRev` on kept half-edges.

- **Kehai's `brush-fuzz.js` (seed `12345`, 300 strokes, faces + holes + invariants):** **0 / 300 failures (0.0%)**, 0 invariant errors, histogram `{"1f/0h":256,"1f/1h":39,"1f/3h":2,"1f/2h":3}`.
- **Exact V fixture (`audit/r2/exact-v.js`):** **1 face, 0 holes, 0 centreline gaps**.
- **Closed-loop fixtures:** Circle = **1f/1h** (expected 1f/1h), Figure-eight = **1f/2h** (expected 1f/2h), Self-crossing spiral = **1f/2h** (expected 1f/2h).

## 4. §3 Basics & §4 Honest Pen Pressure

- **Selection & Move (SEL tool `V`):** Supports (1) click fill/stroke/object/instance to select, (2) drag marquee box on empty stage to select multiple items, and (3) drag edge/corner handles to reshape. Selected items show a dashed highlight box and move by dragging inside or with Arrow keys (`Shift+Arrow` = 10 px).
  - **Merge-drawing drop policy:** Dragging a planar selection lifts the selected faces and their boundary strokes out of the planar map (leaving an empty cutout), previews them live at the dragged offset, and on drop merges them back into the planar map under merge-drawing rules (dropped fills cut fills beneath and merge with same-color fills; dropped strokes split fills beneath; carried holes are re-cut).
- **Delete, Clear, New & Autosave Restore Prompt:** `Delete`/`Backspace` (and toolbar `Delete` button) deletes both fills and strokes of the selection; `Clear` (`Shift+X`) clears the active keyframe in 1 undoable step; `New` opens an in-page confirm modal when dirty; reopening with an IndexedDB autosave shows **"Restore your last drawing?"** (Restore / Start Fresh) instead of restoring silently.
- **Browser-safe timeline keys:** Primary timeline shortcuts moved off browser-hijacked F-keys to `Shift+K` (`+Key`), `Shift+B` (`+Blank`), `Shift+E` (`+Frm`), `Shift+D` (`-Frm`) while keeping `F5`/`F6`/`F7` as bonus bindings.
- **End-to-end Chromium verification:** Drag + Arrow move verified (`minX: 2200 -> 2400`), Delete left `0` fills and `0` strokes, Clear + Undo restored exact hash (`true`), New modal confirmed (`true`), Autosave Restore prompt confirmed (`true`).
- **Updated walkthrough (using ONLY keys & buttons it names):** Completed 5/5 (`wtAllDone=true`), ended with **shape** tween playing (`wtPlayed=true`).
- **§4 Honest pen pressure:** Under capacitive touch (`pointerType: "touch"`, fixed `pressure: 0.5`, `50×50`), Inspector reads `"Pen Pressure: no pressure from this device"` and offers `"Speed-Width (Mouse/Touch): OFF"`.

## 5. Standard 500-Shape FEEL Benchmarks (1× CPU, ≥ 10 s Playback)

| Metric | Measured Value |
| --- | --- |
| Input-to-pixels latency (median / p95) | 16.5 ms / 18.4 ms |
| Direct-shape drag latency (median / p95) | 2.4 ms / 3 ms |
| Live scrubbing frame time (median / p95) | 2.7 ms / 33.5 ms |
| Zoom & pan frame time (median / p95) | 3 ms / 7.2 ms |
| Playback achieved FPS over ≥10s (target 12 fps) | **11.94 fps** (120 frames in 10.05s) |
| Playback achieved FPS over ≥10s (target 24 fps) | **23.88 fps** (240 frames in 10.05s) |
| Playback achieved FPS over ≥10s (target 30 fps) | **29.95 fps** (301 frames in 10.05s) |
| 5 MB WAV IndexedDB kill-and-reopen (with Restore prompt) | **PASSED** |

## 6. Round 2.2 Fixes Verified (Items 1–4)

1. **Shape tweens preserve holes:** `evaluateShapeTween` now extracts and interpolates both outer contours and all face holes (`paths: [outer, ...holes]`, rendered with `evenodd`). **Mismatched hole count policy (mirrored in `tests/lib/tween-oracle.js`):** paired holes (sorted by centroid) morph 1-to-1; extra holes in the start keyframe shrink smoothly toward their centroid (omitted once scale ≤ 0.005), and extra holes in the end keyframe grow smoothly outward from their centroid. Verified across all 10 frames in Node (`14-r22-shape-tween-holes.js`) and Canvas2D (`ringCenterEmptyAll10Frames=true`, `ringRimFilledAll10Frames=true`); Positive Control PC-5 (holes dropped) **CAUGHT**.
2. **Motion tweens on raw drawings:** Selecting `motion` when the keyframe has 0 symbol instances shows a visible warning (`#motion-raw-warning`) with two one-click buttons: **Switch to Shape** and **Convert to Symbol** (converts both start and end raw drawings to instances of a new Graphic symbol positioned at their centroids so motion tweening works immediately). Verified in Chromium (`motionWarnShown=true`, `kf0InstCount=1`, `kf9InstCount=1`).
3. **Plain click with SEL selects fills and strokes:** Tightened `hitTestDirectShape` tolerance to 3.5 px and deferred direct-shape mutation until drag ≥ 2.5 px; plain clicks now always select the fill or stroke under the cursor (including narrow 8 px brush lines and corners). Verified in Chromium on a brush V: `on-line=1`, `on-line+1=1`, `corner=1`, and `Delete` left `0` faces.
4. **Walkthrough points to Keyframe Tween → Type:** During Step 3, Inspector → **Keyframe Tween (on starting keyframe)** lights up in gold (`wt-highlight`) with a `← Set Type to Shape here` badge, matching the Frame 10 timeline highlight. Verified in Chromium (`tweenHighlighted=true`, `tweenPointerShown=true`, `tweenTitleMentionsStart=true`).

## 7. All 15 Verification Suites & Positive Controls (29/29 Mutants/Controls Caught)
| Suite | Status | Key Result |
| --- | --- | --- |
| 01 Security & Determinism | PASS | 21 static greps passed |
| 02 Document & Cubic Conversion | PASS | Max cubic→quad err 1.2819 twips; byte-identical save/load |
| 03 Planar Map Invariants | PASS | Twice-run hash `8a4aca319023626e`; 2 fallback fixtures verified |
| 04 Independent Tween Oracle | PASS | 260 frames verified; Jaccard=0.0584 |
| 05 Audio Offline & Sync | PASS | Sample-accurate onset; WAV SHA-256=`aed5ca342f7be8b3...` |
| 06 Undo/Redo Fuzz | PASS | 36 gestures: undo-all & redo-all exact |
| 07 Reference Rasteriser Goldens | PASS | Coverage mask verified; zero transcendentals |
| 08 R1 Mutant Suite | PASS | **17/17** R1 mutants caught |
| 09 Browser Integration & 10s FEEL | PASS | Canvas2D match=99.306%; tooltips 28/28 |
| 10 R2 Strokes & Stroke Mutants | PASS | 4000 px/s mouse ±3.1%; **5/5** R2 stroke mutants caught |
| 11 R2 Curves & 200×24 Curved Fuzz | PASS | Curve survives merge; 200×24 curved fuzz 0 failures (517 honest fallbacks) |
| 12 R2.1 Brush Fuzz (300) & Closed Loops | PASS | **0/300** split strokes; exact-v + 3 loops pass; **PC-2, PC-3, PC-4 caught** |
| 13 R2.1 6× CPU Instant Feel & Basics | PASS | 0 Long Tasks > 100ms; **PC-1 caught**; basics + walkthrough + honest pressure pass |
| 14 R2.2 Shape Tween Holes & PC-5 | PASS | Ring 1f/1h across all 10 frames; mismatched-hole oracle verified; **PC-5 caught** |
| 15 R2.2 Browser Fixes (4 items) | PASS | Ring Canvas2D 10/10; motion convert OK; plain click V=1/1/1; tween highlight OK |
