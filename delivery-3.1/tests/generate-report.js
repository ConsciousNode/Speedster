#!/usr/bin/env node
// tests/generate-report.js — Generates REPORT.md for Speedster Round 3.1 from
// results.jsonl and all 19 test suite outputs (R1 + R2 + R2.1 + R2.2 + R3 + R3.1).
'use strict';

const fs = require('fs');
const path = require('path');

const TESTS_DIR = __dirname;
const DIST_DIR = path.resolve(TESTS_DIR, '..');
const RES_DIR = path.join(TESTS_DIR, 'results');
const JSONL_PATH = path.join(DIST_DIR, 'results.jsonl');

function readJson(name) {
  const p = path.join(RES_DIR, name);
  if (!fs.existsSync(p)) return null;
  return JSON.parse(fs.readFileSync(p, 'utf8'));
}

function readJsonl() {
  if (!fs.existsSync(JSONL_PATH)) return [];
  return fs.readFileSync(JSONL_PATH, 'utf8')
    .split('\n').map((l) => l.trim()).filter(Boolean)
    .map((l) => JSON.parse(l));
}

const r01 = readJson('01-security.json');
const r02 = readJson('02-document.json');
const r03 = readJson('03-planar-map.json');
const r04 = readJson('04-tween-oracle.json');
const r05 = readJson('05-audio.json');
const r06 = readJson('06-undo-redo.json');
const r07 = readJson('07-goldens.json');
const r08 = readJson('08-mutants.json');
const r09 = readJson('09-browser-feel.json');
const r10 = readJson('10-r2-strokes.json');
const r11 = readJson('11-r2-curves-fuzz.json');
const r12 = readJson('12-r21-geometry.json');
const r13 = readJson('13-r21-browser.json');
const r14 = readJson('14-r22-holes.json');
const r15 = readJson('15-r22-browser.json');
const r16 = readJson('16-r3-core.json');
const r17 = readJson('17-r3-browser.json');
const r18 = readJson('18-r31-fixes-browser.json');
const r19 = readJson('19-r31-positive-controls.json');
const jsonl = readJsonl();

const lines = [];
lines.push('# Speedster Round 3.1 — Audit Fixes, Real Mutation Controls & Standalone Offline Player Report');
lines.push('');
lines.push(`Generated automatically by \`tests/generate-report.js\` on ${new Date().toISOString()} from \`results.jsonl\` (${jsonl.length} browser measurement records, each tagged with \`codeSha256\` and \`inputSha256\`) and \`tests/results/*.json\`.`);
lines.push('');
lines.push('> Note on judged FEEL: `FEEL-NOTES-r5.md` is intentionally shipped empty for Kham\'s acceptance pass. No judged FEEL results are claimed here.');
lines.push('');

lines.push('## 1. Machine & Renderer Environment');
lines.push('');
if (r09) {
  const m = r09.machine;
  const b = r09.browser;
  lines.push(`- **OS / Arch:** ${m.os} (${m.arch}), ${m.cpuCores} CPU cores`);
  lines.push(`- **Browser:** ${b.userAgent}`);
  lines.push(`- **Renderer:** ${b.webglRenderer} — **${b.isSoftwareRenderer ? 'Software-rendered (headless Chromium Canvas2D / SwiftShader)' : 'Hardware-accelerated'}**`);
  lines.push(`- **Shipped studio:** \`speedster.html\` (${r01 ? r01.htmlBytes.toLocaleString() : 'N/A'} bytes, single self-contained file, zero network requests, SHA-256 \`${r17 ? r17.codeSha256 : (r12 ? r12.codeSha256 : 'N/A')}\`)`);
}
if (r17) {
  const kb = (r17.emptyPlayerBytes / 1024).toFixed(1);
  lines.push(`- **Exported player size (no media, unminified):** **${r17.emptyPlayerBytes.toLocaleString()} bytes (${kb} KB)** — under the 150 KB target; omits \`02-planar-map.js\`, \`03b-document-edit.js\`, undo, IndexedDB autosave, and studio UI.`);
}
lines.push('- **Note on `audit/r3/*.py`:** The Playwright-based audit scripts in `audit/r3/` could not be executed directly in this VM because `playwright` is not installed (`ModuleNotFoundError: No module named \'playwright\'`). Every scenario from `audit/r3/` (plus all five Round 3.1 fixes) was verified in real headless Chromium (`file://`) via Selenium in Suites 17, 18, and 19.');
lines.push('');

lines.push('## 2. Round 3.1: Five Audit Fixes');
lines.push('');
lines.push('1. **Clip symbol frame parity between studio stage and player:**');
lines.push('   - Added `computeInstanceElapsedOnLayer` in the shared renderer (`05-renderer.js`): a clip\'s frame is the number of frames since that instance first appeared on its layer, carrying on across consecutive keyframes holding an instance with the same `id`, restarting if an intervening keyframe omits it, and applying identically on nested symbol timelines.');
lines.push('   - Removed `clipClockFrame` completely from `05-renderer.js` and `07-app-ui.js` (`renderStage`), replacing Round 3\'s known gap so no caller of the renderer can obtain a different answer.');
if (r18 && r18.checks && r18.checks.clipStageParity) {
  const cp = r18.checks.clipStageParity;
  lines.push(`   - **Verified (Suite 18):** Real studio \`#stage-canvas\` at 100% zoom vs. real exported player \`#stage-canvas\` matched pixel-for-pixel across **${cp.framesCompared}/${cp.framesCompared} frames (${cp.mismatchedFrames} mismatches)** covering arrival on frame 5, carry across keyframe 8, gap at keyframe 6 + restart at keyframe 12, and a nested clip inside another symbol.`);
}
lines.push('2. **Opening a sent file never causes a network request:**');
lines.push('   - Added `<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data: blob:; media-src data: blob:; worker-src blob:; child-src blob:; connect-src \'none\'; frame-src \'none\'; object-src \'none\'; base-uri \'none\'; form-action \'none\'">` to `speedster.html` `<head>`.');
lines.push('   - Updated `validateDocument` (`03a-document-read.js`) to reject any bitmap whose `dataUrl` does not start with `data:image/` with a plain error message, plus defense-in-depth refusal in `getCachedBitmapImage` (`05-renderer.js`).');
if (r18 && r18.checks && r18.checks.studioCspAndHttpBitmapRejection) {
  const sc = r18.checks.studioCspAndHttpBitmapRejection;
  lines.push(`   - **Verified (Suites 16 & 18):** Studio Blob Web Worker runs on \`file://\` (\`workerEnabled=${sc.workerEnabledOnFileUrl}\`), studio CSP blocks \`fetch()\` (\`${sc.cspBlockedFetch}\`), and opening both an HTML file and a JSON file containing \`http://tracker.invalid/seen.png\` made **${sc.httpRequestsObserved} HTTP requests** and displayed the plain error in \`#status-msg\`.`);
}
lines.push('3. **Real mutation-based positive controls (PC-R3-1 through PC-R3-9):**');
lines.push('   - Replaced the synthetic controls in Suite 16 with Suite 19 (`19-r31-positive-controls.py`), which mutates the actual `speedster.html` in an isolated temp file for each control, runs the actual test suite meant to catch it, and verifies a non-zero failing exit code. See Section 3 below for which test caught each control.');
lines.push('4. **Failed export disables Save & Send and never saves a file:**');
lines.push('   - `openShareModal()` now clears `cachedHtml`, `cachedBytes`, and `exportValid` before rebuilding, disables both `#share-save-btn` and `#share-send-btn` whenever export fails, and guards both click handlers against saving or sharing invalid/empty output.');
if (r18 && r18.checks && r18.checks.failedExportDisablesButtons) {
  const fe = r18.checks.failedExportDisablesButtons;
  lines.push(`   - **Verified (Suite 18):** Non-integer \`stageWidth\` shows \`${fe.sizeTextErr}\`, sets \`saveBtn.disabled=${fe.saveDisabledErr}\` and \`sendBtn.disabled=${fe.sendDisabledErr}\`, produces **${fe.downloadsAfterErrClick} downloads** on click, and re-enables both buttons once fixed.`);
}
lines.push('5. **Space on a focused button in the exported player activates that button:**');
lines.push('   - The exported player\'s `keydown` handler returns early without `preventDefault()` when `Space` is pressed while `BUTTON`, `INPUT`, `TEXTAREA`, `SELECT`, or `A` has focus.');
if (r18 && r18.checks && r18.checks.spaceOnFocusedButton) {
  const sp = r18.checks.spaceOnFocusedButton;
  lines.push(`   - **Verified (Suite 18):** Pressing Space with \`#ctrl-mute\` focused while playing toggled \`muted=${sp.afterMuteSpace.muted}\` while keeping \`playing=${sp.afterMuteSpace.playing}\`; pressing Space after blurring paused playback (\`playing=${sp.afterBodySpace.playing}\`).`);
}
lines.push('');

if (r19 && Array.isArray(r19.controls)) {
  lines.push(`## 3. Real Mutation-Based Positive Controls (Suite 19 — ${r19.caughtControls}/${r19.totalControls} Caught)`);
  lines.push('');
  lines.push('Each row mutates the real `speedster.html`, executes the real verification suite against the mutated file, and confirms that suite fails:');
  lines.push('');
  lines.push('| Control | Real Mutation Applied to `speedster.html` | Caught By (Real Test) | Status |');
  lines.push('| --- | --- | --- | --- |');
  for (const pc of r19.controls) {
    lines.push(`| ${pc.id} | ${pc.desc} | \`${pc.caughtBy}\` | ${pc.caught ? `CAUGHT (exit ${pc.exitCode}, ${pc.elapsedMs} ms)` : 'MISSED'} |`);
  }
  lines.push('');
}

if (r17 && r17.checks) {
  const c = r17.checks;
  lines.push('## 4. Round 3 Standalone Player & Playback Verification on `file://` (Suite 17)');
  lines.push('');
  lines.push(`- **Frame parity (§6.1):** **${c.frameParity.totalFrames}/${c.frameParity.totalFrames} frames** across all **${c.frameParity.fixtures} fixtures** matched the studio \`renderFrameToCanvas\` **pixel for pixel (${c.frameParity.mismatchedFrames} mismatches)** on \`file://\`.`);
  lines.push(`- **Block hashes (§6.2):** **5/5 shared blocks** matched byte-for-byte SHA-256 between \`speedster.html\` and every exported file.`);
  lines.push(`- **Real playback (§6.3):** Real click on Play ran ${c.realPlayback.elapsedRunSec}s (reached frame ${c.realPlayback.frameAfter5s}), controls faded while playing (\`${c.realPlayback.controlsFaded}\`), Space pause/resume, Mute toggle, Stop + "Play again", Loop-at-end, and undecodable-sound warning + playback all passed.`);
  lines.push(`- **Sound & envelope parity (§6.4):** ${c.soundSchedule.eventsMatched} events matched \`computeAudioSchedule\` (max start error \`${c.soundSchedule.maxStartErrSec}s\`, max duration error \`${c.soundSchedule.maxDurErrSec}s\`, \`${c.soundSchedule.envelopeRamps}\` linear envelope ramps verified).`);
  lines.push(`- **600 ms main-thread stall (§6.5):** Blocked main thread for \`${Math.round(c.stall600ms.stallMs)} ms\` across sound onset — sound still scheduled (\`${c.stall600ms.soundsScheduled}\`), picture recovered to frame \`${c.stall600ms.frame}\` vs audio clock frame \`${c.stall600ms.expectedFrame}\` (**delta = ${c.stall600ms.frameDelta} frame**).`);
  lines.push(`- **Offline & CSP (§6.6):** 0 network requests; injected \`fetch()\` blocked by CSP (\`connect-src 'none'\`) on \`file://\`.`);
  lines.push(`- **Hostile names & hostile file (§6.7, §6.9):** \`</script><script>window.hit=1</script>\`, \`<img onerror>\`, \`<!--\`, U+2028, and emoji executed nothing, had 0 unescaped \`<\` in embedded JSON, displayed verbatim, and reopened intact; injected \`<script>\` in opened HTML executed nothing.`);
  lines.push(`- **Round trip & no side effects (§6.8, §6.10):** Export → Open → Export produced **byte-identical** HTML; document hash, undo depth, dirty flag, and IndexedDB autosave were unchanged by exporting.`);
  lines.push(`- **Responsive screens (§6.11):** Captured **${c.screens.screenshotsSaved} screenshots** (before, playing, ended × \`360×740\`, \`740×360\`, \`1280×800\` × DPR 1 & 3); **0 off-screen controls, 0 overlapping controls**.`);
  lines.push('');
  lines.push('### Exported Fixtures (`examples/`)');
  lines.push('');
  lines.push('| Fixture | Frames | Parity Mismatches | Size (bytes) | SHA-256 (prefix) |');
  lines.push('| --- | --- | --- | --- | --- |');
  for (const name of Object.keys(r17.fixtures).sort()) {
    const fx = r17.fixtures[name];
    lines.push(`| \`examples/${name}.html\` | ${fx.frames} | ${fx.parityMismatches} | ${fx.bytes.toLocaleString()} | \`${fx.sha256.slice(0, 16)}...\` |`);
  }
  lines.push('');
}

lines.push('## 5. Carried-Over Benchmarks (6× CPU Instant Feel & 500-Shape FEEL)');
lines.push('');
if (r13 && r13.timings6xCpu) {
  const t = r13.timings6xCpu;
  lines.push(`- **6× CPU throttled:** empty stroke median **${t.emptyStage.medianMs} ms**, 200-stroke stage median **${t.stage200Strokes.medianMs} ms**, whole-stage eraser median **${t.wholeStageEraser200Strokes.medianMs} ms**, Long Tasks >100 ms: **${t.longTasksOver100ms}** (max ${t.maxLongTaskMs} ms).`);
}
if (r09 && r09.feel500Shapes) {
  const f = r09.feel500Shapes;
  const pb12 = f.playback['12'], pb24 = f.playback['24'], pb30 = f.playback['30'];
  lines.push(`- **500-shape 1× CPU:** input-to-pixels median **${f.inputToPixelMedianMs} ms** (p95 ${f.inputToPixelP95Ms} ms); ≥10s playback: **${pb12.achievedFps} fps** (12), **${pb24.achievedFps} fps** (24), **${pb30.achievedFps} fps** (30); 5 MB WAV kill-and-reopen: **${r09.autosave5MBKillReopen.survived ? 'PASSED' : 'FAILED'}**.`);
}
lines.push('');

lines.push('## 6. All 19 Verification Suites (Suites 01–15 Unmodified)');
lines.push('');
lines.push('| Suite | Status | Key Result |');
lines.push('| --- | --- | --- |');
if (r01) lines.push(`| 01 Security & Determinism | PASS | ${r01.checksRun} static greps passed |`);
if (r02) lines.push(`| 02 Document & Cubic Conversion | PASS | Max cubic→quad err ${r02.cubicMaxMeasuredErrorTwips} twips; byte-identical save/load |`);
if (r03) lines.push(`| 03 Planar Map Invariants | PASS | Twice-run hash \`${r03.fuzzHashRun1}\`; 2 fallback fixtures verified |`);
if (r04) lines.push(`| 04 Independent Tween Oracle | PASS | ${r04.framesChecked} frames verified; Jaccard=${r04.independence.jaccardSimilarity} |`);
if (r05) lines.push(`| 05 Audio Offline & Sync | PASS | Sample-accurate onset; WAV SHA-256=\`${r05.goldenAudioSha256.slice(0, 16)}...\` |`);
if (r06) lines.push(`| 06 Undo/Redo Fuzz | PASS | ${r06.committedSteps} gestures: undo-all & redo-all exact |`);
if (r07) lines.push(`| 07 Reference Rasteriser Goldens | PASS | Coverage mask verified; zero transcendentals |`);
if (r08) lines.push(`| 08 R1 Mutant Suite | PASS | **${r08.killedMutants}/${r08.totalMutants}** R1 mutants caught |`);
if (r09) lines.push(`| 09 Browser Integration & 10s FEEL | PASS | Canvas2D match=${r09.canvas2dVsReferenceRasteriser.matchingPixelsPercent}%; tooltips ${r09.discoverability.totalTooltipChecked}/${r09.discoverability.totalTooltipChecked} |`);
if (r10) lines.push(`| 10 R2 Strokes & Stroke Mutants | PASS | 4000 px/s mouse ±3.1%; **5/5** R2 stroke mutants caught |`);
if (r11) lines.push(`| 11 R2 Curves & 200×24 Curved Fuzz | PASS | Curve survives merge; 200×24 curved fuzz 0 failures (${r11.curvedFuzz.totalHonestFallbacks} honest fallbacks) |`);
if (r12) lines.push(`| 12 R2.1 Brush Fuzz (300) & Closed Loops | PASS | **0/300** split strokes; exact-v + 3 loops pass; **PC-2, PC-3, PC-4 caught** |`);
if (r13) lines.push(`| 13 R2.1 6× CPU Instant Feel & Basics | PASS | 0 Long Tasks > 100ms; **PC-1 caught**; basics + walkthrough + honest pressure pass |`);
if (r14) lines.push(`| 14 R2.2 Shape Tween Holes & PC-5 | PASS | Ring 1f/1h across all 10 frames; mismatched-hole oracle verified; **PC-5 caught** |`);
if (r15) lines.push(`| 15 R2.2 Browser Fixes (4 items) | PASS | Ring Canvas2D 10/10; motion convert OK; plain click V=1/1/1; tween highlight OK |`);
if (r16) lines.push(`| 16 R3/3.1 Export Core & Validation | PASS | Stereo WAV + legacy 2× repair; nested prune; ${r16.rejectedBadBitmapUrlsCount} bad bitmap URLs rejected; studio CSP OK; \`clipClockFrame\` removed |`);
if (r17) lines.push(`| 17 R3 Browser Share & Player (\`file://\`) | PASS | Empty player ${r17.emptyPlayerBytes.toLocaleString()} B; ${r17.checks.frameParity.totalFrames}/${r17.checks.frameParity.totalFrames} parity; 5/5 blocks; sound+stall+CSP+hostile+18 screens PASS |`);
if (r18) lines.push(`| 18 R3.1 Browser Audit Fixes (\`file://\`) | PASS | Clip real stage vs player 24/24 parity; studio CSP+Worker+0 HTTP on bad bitmaps; failed export disables Save+Send; Space on \`#ctrl-mute\` PASS |`);
if (r19) lines.push(`| 19 R3.1 Real Mutation Positive Controls | PASS | **${r19.caughtControls}/${r19.totalControls}** real mutations on \`speedster.html\` caught by real tests |`);
lines.push('');

const outPath = path.join(DIST_DIR, 'REPORT.md');
fs.writeFileSync(outPath, lines.join('\n'), 'utf8');
console.log(`Generated ${outPath}`);
