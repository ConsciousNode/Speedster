# Speedster Round 3 — Standalone Offline HTML Player & Playback Fixes Report

Generated automatically by `tests/generate-report.js` on 2026-12-30T22:12:03.261Z from `results.jsonl` (40 browser measurement records, each tagged with `codeSha256` and `inputSha256`) and `tests/results/*.json`.

> Note on judged FEEL: `FEEL-NOTES-r5.md` is intentionally shipped empty for Kham's acceptance pass. No judged FEEL results are claimed here.

## 1. Machine & Renderer Environment

- **OS / Arch:** Linux-6.12.105+-x86_64-with-glibc2.36 (x86_64), 2 CPU cores
- **Browser:** Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/156.0.0.0 Safari/537.36
- **Renderer:** ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver) — **Software-rendered (headless Chromium Canvas2D / SwiftShader)**
- **Shipped studio:** `speedster.html` (366,924 bytes, single self-contained file, zero network requests, SHA-256 `57632bf09371baf49ee8e698d40e498571f14c4500e52ca64c4b048e0b9d4323`)
- **Exported player size (no media, unminified):** **101,840 bytes (99.5 KB)** — under the 150 KB target; omits `02-planar-map.js`, `03b-document-edit.js`, undo, IndexedDB autosave, and studio UI.

## 2. Round 3: Share Button, Standalone Player & Shared Engine (§1–§4)

### One Playback Engine, Byte-for-Byte Shared
- The studio extracts 5 labeled source blocks verbatim from its own `<script>` tags (`01-math.js`, `03a-document-read.js`, `04-tween-and-audio.js`, `05-renderer.js`, `06-playback-engine.js`) and embeds them into every exported HTML file with source labels. Editing, planar commits (`02-planar-map.js`), undo (`03b-document-edit.js`), and IndexedDB autosave (`06-storage-audio.js`) are omitted.
- Every exported file carries a strict `Content-Security-Policy` meta tag (`default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; connect-src 'none'; ...`), embeds the pruned document as canonical JSON escaped against `</script>`, `<!--`, and U+2028/U+2029 inside `<script id="speedster-data" type="application/json">`, and produces byte-identical output for the same document and options.
- **Open** in the studio accepts both `.json` snapshots and exported `.html` cartoons by extracting `#speedster-data` purely as text (never executing any HTML or scripts).

### Three Playback Bugs Fixed (§3) & Audio-Master Sync
1. **Dropped frames no longer lose sounds:** `06-playback-engine.js` schedules all sound events for the current pass onto the Web Audio graph (`AudioBufferSourceNode.start(origin + ev.startTimeSec, offset, duration)`), so main-thread stalls across a sound onset cannot drop the sound.
2. **Volume envelope matches offline in live playback:** `applyVolumeEnvelope` schedules `setValueAtTime` + `linearRampToValueAtTime` ramps on `GainNode.gain` in both live playback and `renderTimelineOfflineBrowser`.
3. **Stereo WAV length fixed (+ legacy repair):** `decodeWavPcm16` now returns `lengthSamples = Math.floor(samples.length / channels)`, the studio importer stores `wav.lengthSamples`, `getSoundLengthSamples` automatically detects and repairs older 2.2 documents that stored interleaved `2×` sample counts, and `mixAudioOfflinePCM` / WAV fallback de-interleave stereo channels.
4. **Audio-master sync:** While playable sound is running, `audioCtx.currentTime - passOriginCtxTime` drives the displayed frame (jumping immediately to the audio frame after any stall). Without sound, `C.tickPlaybackClock` is used as before.

### Known Gap (Not Changed in Round 3, per §3)
- **Clip symbol timelines:** The studio gives every clip symbol the main timeline's frame, so clips restart when the main timeline loops (Round 1 asked for independent clip timelines). Per SPEC-R3 §3, this was intentionally left unchanged so the player matches the studio as it is now.

### Earlier Test Suites
- All 15 earlier test suites (`01` through `15`) pass without any modifications to their test code.

## 3. Round 3 Browser Verification on `file://` (Suite 17)

- **Frame parity (§6.1):** **148/148 frames** across all **11 fixtures** matched the studio `renderFrameToCanvas` **pixel for pixel (0 mismatches)** on `file://`.
- **Block hashes (§6.2):** **5/5 shared blocks** matched byte-for-byte SHA-256 between `speedster.html` and every exported file.
- **Real playback (§6.3):** Real click on Play ran 5.58s (reached frame 125), controls faded while playing (`true`), Space pause/resume, Mute toggle, Stop + "Play again", Loop-at-end, and undecodable-sound warning + playback all passed.
- **Sound & envelope parity (§6.4):** 4 events matched `computeAudioSchedule` (max start error `0s`, max duration error `0s`, `2` linear envelope ramps verified).
- **600 ms main-thread stall (§6.5):** Blocked main thread for `600 ms` across sound onset — sound still scheduled (`1`), picture recovered to frame `16` vs audio clock frame `16` (**delta = 0 frame**).
- **Offline & CSP (§6.6):** 0 network requests; injected `fetch()` blocked by CSP (`connect-src 'none'`) on `file://`.
- **Hostile names & hostile file (§6.7, §6.9):** `</script><script>window.hit=1</script>`, `<img onerror>`, `<!--`, U+2028, and emoji executed nothing, displayed verbatim, and reopened intact; injected `<script>` in opened HTML executed nothing.
- **Round trip & no side effects (§6.8, §6.10):** Export → Open → Export produced **byte-identical** HTML; document hash, undo depth, dirty flag, and IndexedDB autosave were unchanged by exporting.
- **Responsive screens (§6.11):** Captured **18 screenshots** (before, playing, ended × `360×740`, `740×360`, `1280×800` × DPR 1 & 3); **0 off-screen controls, 0 overlapping controls**.

### Exported Fixtures (`examples/`)

| Fixture | Frames | Parity Mismatches | Size (bytes) | SHA-256 (prefix) |
| --- | --- | --- | --- | --- |
| `examples/01-shapes-with-holes.html` | 8 | 0 | 102,719 | `ede216aee22b412b...` |
| `examples/02-motion-tween-easing.html` | 10 | 0 | 103,470 | `4b59ead812e20b11...` |
| `examples/03-shape-tween-hole.html` | 10 | 0 | 103,840 | `00544b857344cb5b...` |
| `examples/04-mask-layer.html` | 6 | 0 | 102,843 | `4f41511da0b8b784...` |
| `examples/05-motion-guide.html` | 10 | 0 | 103,890 | `7dad9b4536f7920d...` |
| `examples/06-nested-symbols.html` | 10 | 0 | 105,978 | `1944b54d954d8ac9...` |
| `examples/07-bitmap-and-gradients.html` | 6 | 0 | 103,681 | `7bc374d0334ebf23...` |
| `examples/08-stream-sound.html` | 24 | 0 | 162,193 | `8193e39847a997bd...` |
| `examples/09-event-sound-envelope.html` | 24 | 0 | 162,272 | `c95c9ef4f2edec8e...` |
| `examples/10-stereo-wav.html` | 24 | 0 | 196,918 | `513f730b78c5fbf1...` |
| `examples/11-all-features.html` | 16 | 0 | 270,090 | `875c1ecaa0139d61...` |

## 4. Carried-Over Benchmarks (6× CPU Instant Feel & 500-Shape FEEL)

- **6× CPU throttled:** empty stroke median **29.4 ms**, 200-stroke stage median **108.2 ms**, whole-stage eraser median **94.4 ms**, Long Tasks >100 ms: **0** (max 0 ms).
- **500-shape 1× CPU:** input-to-pixels median **16.6 ms** (p95 17.3 ms); ≥10s playback: **11.94 fps** (12), **23.88 fps** (24), **29.94 fps** (30); 5 MB WAV kill-and-reopen: **PASSED**.

## 5. All 17 Verification Suites & Positive Controls (38/38 Mutants/Controls Caught)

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
| 16 R3 Export Core & 9 Positive Controls | PASS | Stereo WAV + legacy 2× repair OK; nested prune OK; **9/9 R3 positive controls caught** |
| 17 R3 Browser Share & Player (`file://`) | PASS | Empty player 101,840 B; 148/148 parity; 5/5 blocks; sound+stall+CSP+hostile+18 screens PASS |
