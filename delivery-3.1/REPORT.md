# Speedster Round 3.1 — Audit Fixes, Real Mutation Controls & Standalone Offline Player Report

Generated automatically by `tests/generate-report.js` on 2026-12-30T22:41:34.701Z from `results.jsonl` (53 browser measurement records, each tagged with `codeSha256` and `inputSha256`) and `tests/results/*.json`.

> Note on judged FEEL: `FEEL-NOTES-r5.md` is intentionally shipped empty for Kham's acceptance pass. No judged FEEL results are claimed here.

## 1. Machine & Renderer Environment

- **OS / Arch:** Linux-6.12.105+-x86_64-with-glibc2.36 (x86_64), 2 CPU cores
- **Browser:** Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/156.0.0.0 Safari/537.36
- **Renderer:** ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver) — **Software-rendered (headless Chromium Canvas2D / SwiftShader)**
- **Shipped studio:** `speedster.html` (370,086 bytes, single self-contained file, zero network requests, SHA-256 `2e5e01201d61c329cfb94732b1529eb226f10f5800a4cf82d662184bd72faf17`)
- **Exported player size (no media, unminified):** **103,916 bytes (101.5 KB)** — under the 150 KB target; omits `02-planar-map.js`, `03b-document-edit.js`, undo, IndexedDB autosave, and studio UI.
- **Note on `audit/r3/*.py`:** The Playwright-based audit scripts in `audit/r3/` could not be executed directly in this VM because `playwright` is not installed (`ModuleNotFoundError: No module named 'playwright'`). Every scenario from `audit/r3/` (plus all five Round 3.1 fixes) was verified in real headless Chromium (`file://`) via Selenium in Suites 17, 18, and 19.

## 2. Round 3.1: Five Audit Fixes

1. **Clip symbol frame parity between studio stage and player:**
   - Added `computeInstanceElapsedOnLayer` in the shared renderer (`05-renderer.js`): a clip's frame is the number of frames since that instance first appeared on its layer, carrying on across consecutive keyframes holding an instance with the same `id`, restarting if an intervening keyframe omits it, and applying identically on nested symbol timelines.
   - Removed `clipClockFrame` completely from `05-renderer.js` and `07-app-ui.js` (`renderStage`), replacing Round 3's known gap so no caller of the renderer can obtain a different answer.
   - **Verified (Suite 18):** Real studio `#stage-canvas` at 100% zoom vs. real exported player `#stage-canvas` matched pixel-for-pixel across **24/24 frames (0 mismatches)** covering arrival on frame 5, carry across keyframe 8, gap at keyframe 6 + restart at keyframe 12, and a nested clip inside another symbol.
2. **Opening a sent file never causes a network request:**
   - Added `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; worker-src blob:; child-src blob:; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">` to `speedster.html` `<head>`.
   - Updated `validateDocument` (`03a-document-read.js`) to reject any bitmap whose `dataUrl` does not start with `data:image/` with a plain error message, plus defense-in-depth refusal in `getCachedBitmapImage` (`05-renderer.js`).
   - **Verified (Suites 16 & 18):** Studio Blob Web Worker runs on `file://` (`workerEnabled=true`), studio CSP blocks `fetch()` (`true`), and opening both an HTML file and a JSON file containing `http://tracker.invalid/seen.png` made **0 HTTP requests** and displayed the plain error in `#status-msg`.
3. **Real mutation-based positive controls (PC-R3-1 through PC-R3-9):**
   - Replaced the synthetic controls in Suite 16 with Suite 19 (`19-r31-positive-controls.py`), which mutates the actual `speedster.html` in an isolated temp file for each control, runs the actual test suite meant to catch it, and verifies a non-zero failing exit code. See Section 3 below for which test caught each control.
4. **Failed export disables Save & Send and never saves a file:**
   - `openShareModal()` now clears `cachedHtml`, `cachedBytes`, and `exportValid` before rebuilding, disables both `#share-save-btn` and `#share-send-btn` whenever export fails, and guards both click handlers against saving or sharing invalid/empty output.
   - **Verified (Suite 18):** Non-integer `stageWidth` shows `Error: Cannot export invalid document: Stage dimensions must be integer twips`, sets `saveBtn.disabled=true` and `sendBtn.disabled=true`, produces **0 downloads** on click, and re-enables both buttons once fixed.
5. **Space on a focused button in the exported player activates that button:**
   - The exported player's `keydown` handler returns early without `preventDefault()` when `Space` is pressed while `BUTTON`, `INPUT`, `TEXTAREA`, `SELECT`, or `A` has focus.
   - **Verified (Suite 18):** Pressing Space with `#ctrl-mute` focused while playing toggled `muted=true` while keeping `playing=true`; pressing Space after blurring paused playback (`playing=false`).

## 3. Real Mutation-Based Positive Controls (Suite 19 — 9/9 Caught)

Each row mutates the real `speedster.html`, executes the real verification suite against the mutated file, and confirms that suite fails:

| Control | Real Mutation Applied to `speedster.html` | Caught By (Real Test) | Status |
| --- | --- | --- | --- |
| PC-R3-1 | Renderer block altered by 1 character in export | `17-r3-browser-share-and-player.py (Check #2: block hash check)` | CAUGHT (exit 1, 1781 ms) |
| PC-R3-2 | Sound scheduled 2 frames late | `17-r3-browser-share-and-player.py (Check #4: sound scheduling oracle)` | CAUGHT (exit 1, 2371 ms) |
| PC-R3-3 | Round 2.2 frame-match sound code put back (misses sound across 600 ms stall) | `17-r3-browser-share-and-player.py (Check #5: 600 ms stall audio test)` | CAUGHT (exit 1, 2968 ms) |
| PC-R3-4 | Volume envelope held constant (no linearRampToValueAtTime) | `17-r3-browser-share-and-player.py (Check #4: volume envelope ramp check)` | CAUGHT (exit 1, 2369 ms) |
| PC-R3-5 | Unescaped '<' in embedded JSON | `17-r3-browser-share-and-player.py (Check #7: hostile names XSS check)` | CAUGHT (exit 1, 2121 ms) |
| PC-R3-6 | CSP policy meta tag removed from export | `17-r3-browser-share-and-player.py (Check #6: offline & CSP check)` | CAUGHT (exit 1, 2342 ms) |
| PC-R3-7 | Timestamp injected into export HTML | `17-r3-browser-share-and-player.py (Check #8: round-trip byte-identical export)` | CAUGHT (exit 1, 2259 ms) |
| PC-R3-8 | Open executing the file's scripts | `17-r3-browser-share-and-player.py (Check #9: hostile file Open check)` | CAUGHT (exit 1, 2216 ms) |
| PC-R3-9 | Symbol only used inside another symbol dropped as unused | `16-r3-export-core-and-controls.js (Test #2: reachability pruning check)` | CAUGHT (exit 1, 336 ms) |

## 4. Round 3 Standalone Player & Playback Verification on `file://` (Suite 17)

- **Frame parity (§6.1):** **148/148 frames** across all **11 fixtures** matched the studio `renderFrameToCanvas` **pixel for pixel (0 mismatches)** on `file://`.
- **Block hashes (§6.2):** **5/5 shared blocks** matched byte-for-byte SHA-256 between `speedster.html` and every exported file.
- **Real playback (§6.3):** Real click on Play ran 5.57s (reached frame 125), controls faded while playing (`true`), Space pause/resume, Mute toggle, Stop + "Play again", Loop-at-end, and undecodable-sound warning + playback all passed.
- **Sound & envelope parity (§6.4):** 4 events matched `computeAudioSchedule` (max start error `0s`, max duration error `0s`, `2` linear envelope ramps verified).
- **600 ms main-thread stall (§6.5):** Blocked main thread for `600 ms` across sound onset — sound still scheduled (`1`), picture recovered to frame `16` vs audio clock frame `16` (**delta = 0 frame**).
- **Offline & CSP (§6.6):** 0 network requests; injected `fetch()` blocked by CSP (`connect-src 'none'`) on `file://`.
- **Hostile names & hostile file (§6.7, §6.9):** `</script><script>window.hit=1</script>`, `<img onerror>`, `<!--`, U+2028, and emoji executed nothing, had 0 unescaped `<` in embedded JSON, displayed verbatim, and reopened intact; injected `<script>` in opened HTML executed nothing.
- **Round trip & no side effects (§6.8, §6.10):** Export → Open → Export produced **byte-identical** HTML; document hash, undo depth, dirty flag, and IndexedDB autosave were unchanged by exporting.
- **Responsive screens (§6.11):** Captured **18 screenshots** (before, playing, ended × `360×740`, `740×360`, `1280×800` × DPR 1 & 3); **0 off-screen controls, 0 overlapping controls**.

### Exported Fixtures (`examples/`)

| Fixture | Frames | Parity Mismatches | Size (bytes) | SHA-256 (prefix) |
| --- | --- | --- | --- | --- |
| `examples/01-shapes-with-holes.html` | 8 | 0 | 104,795 | `c44645b05a10035c...` |
| `examples/02-motion-tween-easing.html` | 10 | 0 | 105,546 | `8eb36101415b193b...` |
| `examples/03-shape-tween-hole.html` | 10 | 0 | 105,916 | `077626fcad634fb4...` |
| `examples/04-mask-layer.html` | 6 | 0 | 104,919 | `bc4cf26bfb1e1a1a...` |
| `examples/05-motion-guide.html` | 10 | 0 | 105,966 | `31ea96a75a6820e7...` |
| `examples/06-nested-symbols.html` | 10 | 0 | 108,054 | `5b4c0d1dbdef4698...` |
| `examples/07-bitmap-and-gradients.html` | 6 | 0 | 105,757 | `df835c261ba5e7af...` |
| `examples/08-stream-sound.html` | 24 | 0 | 164,269 | `1d505bf9720cba7b...` |
| `examples/09-event-sound-envelope.html` | 24 | 0 | 164,348 | `50643b0cf5371164...` |
| `examples/10-stereo-wav.html` | 24 | 0 | 198,994 | `4ce607c316d1812a...` |
| `examples/11-all-features.html` | 16 | 0 | 272,166 | `1a80ed71069c36f3...` |

## 5. Carried-Over Benchmarks (6× CPU Instant Feel & 500-Shape FEEL)

- **6× CPU throttled:** empty stroke median **27.9 ms**, 200-stroke stage median **119.7 ms**, whole-stage eraser median **97.8 ms**, Long Tasks >100 ms: **0** (max 0 ms).
- **500-shape 1× CPU:** input-to-pixels median **16.5 ms** (p95 17.6 ms); ≥10s playback: **11.94 fps** (12), **23.88 fps** (24), **29.95 fps** (30); 5 MB WAV kill-and-reopen: **PASSED**.

## 6. All 19 Verification Suites (Suites 01–15 Unmodified)

| Suite | Status | Key Result |
| --- | --- | --- |
| 01 Security & Determinism | PASS | 21 static greps passed |
| 02 Document & Cubic Conversion | PASS | Max cubic→quad err 1.2819 twips; byte-identical save/load |
| 03 Planar Map Invariants | PASS | Twice-run hash `8a4aca319023626e`; 2 fallback fixtures verified |
| 04 Independent Tween Oracle | PASS | 260 frames verified; Jaccard=0.0548 |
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
| 16 R3/3.1 Export Core & Validation | PASS | Stereo WAV + legacy 2× repair; nested prune; 6 bad bitmap URLs rejected; studio CSP OK; `clipClockFrame` removed |
| 17 R3 Browser Share & Player (`file://`) | PASS | Empty player 103,916 B; 148/148 parity; 5/5 blocks; sound+stall+CSP+hostile+18 screens PASS |
| 18 R3.1 Browser Audit Fixes (`file://`) | PASS | Clip real stage vs player 24/24 parity; studio CSP+Worker+0 HTTP on bad bitmaps; failed export disables Save+Send; Space on `#ctrl-mute` PASS |
| 19 R3.1 Real Mutation Positive Controls | PASS | **9/9** real mutations on `speedster.html` caught by real tests |
