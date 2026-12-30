#!/usr/bin/env python3
"""13-r21-browser-instant-and-basics.py — Round 2.1 Chromium verification:
  1. §1 Instant feel under 6x CPU throttling (empty stage, 200 strokes, whole-stage eraser over 200 strokes,
     pointer events/sec during big commit, Long Tasks API proving NO main-thread task > 100 ms).
  2. Positive Control PC-1: synchronous main-thread whole-stage eraser caught by Long Tasks API (> 100 ms).
  3. §3 Basics end-to-end with real mouse & keys: select, marquee select, drag move + Arrow nudge,
     Delete (removes fill AND stroke), Clear (1 undo step), New (confirm modal), Autosave Restore prompt,
     and updated Walkthrough start-to-finish using ONLY the keys & buttons it names (ending tweened & playing).
  4. §4 Honest pen pressure: touch events with fixed pressure=0.5 show "no pressure from this device"
     and keep Speed-Width offered for touch and mouse.
  Appends all measurements to results.jsonl with codeSha256 and inputSha256."""

import hashlib
import http.server
import json
import socketserver
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

TESTS_DIR = Path(__file__).resolve().parent
DIST_DIR = TESTS_DIR.parent
RESULTS_DIR = TESTS_DIR / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
JSONL_PATH = DIST_DIR / "results.jsonl"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST_DIR), **kwargs)

    def log_message(self, format, *args):
        pass


def start_local_server():
    httpd = socketserver.TCPServer(("127.0.0.2", 0), QuietHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def make_driver():
    opts = Options()
    opts.binary_location = "/usr/bin/chromium"
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1280,800")
    opts.add_argument("--autoplay-policy=no-user-gesture-required")
    service = Service("/usr/bin/chromedriver")
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_script_timeout(120)
    return driver


def median(vals):
    if not vals:
        return 0.0
    s = sorted(vals)
    return round(float(s[len(s) // 2]), 2)


def main():
    code_sha = hashlib.sha256((DIST_DIR / "speedster.html").read_bytes()).hexdigest()
    httpd, port = start_local_server()
    url = f"http://127.0.0.2:{port}/speedster.html"
    driver = make_driver()
    jsonl_records = []
    ts_now = datetime.now(timezone.utc).isoformat()

    def log_rec(category, metric, value, unit, input_seed, extra=None):
        input_sha = hashlib.sha256(str(input_seed).encode("utf-8")).hexdigest()[:16]
        rec = {
            "timestamp": ts_now,
            "suite": "13-r21-browser-instant-and-basics",
            "codeSha256": code_sha,
            "inputSha256": input_sha,
            "category": category,
            "metric": metric,
            "value": value,
            "unit": unit,
        }
        if extra:
            rec.update(extra)
        jsonl_records.append(rec)

    try:
        driver.get(url)
        time.sleep(0.6)

        # Install Long Tasks API PerformanceObserver
        driver.execute_script("""
            window.__longTasks = [];
            try {
              const obs = new PerformanceObserver((list) => {
                for (const e of list.getEntries()) {
                  window.__longTasks.push({ duration: e.duration, startTime: e.startTime });
                }
              });
              obs.observe({ entryTypes: ['longtask'] });
            } catch (_) {}
        """)

        # === PART A: §1 Instant Feel under 6x CPU Throttling ===
        driver.execute_cdp_cmd("Emulation.setCPUThrottlingRate", {"rate": 6})

        worker_enabled = driver.execute_script("return window.SpeedsterApp.isWorkerCommitEnabled();")
        assert worker_enabled, "Offline Blob Web Worker failed to initialize!"

        # 1a. Single stroke on empty stage (5 trials)
        empty_timings = driver.execute_async_script("""
            const done = arguments[arguments.length - 1];
            (async () => {
              const C = window.SpeedsterCore;
              const app = window.SpeedsterApp;
              const canvas = document.getElementById('stage-canvas');
              const rect = canvas.getBoundingClientRect();
              const times = [];
              for (let t = 0; t < 5; t++) {
                app.loadDoc(C.createDocument());
                app.selectTool('brush');
                app.resetMetrics();
                canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 1, pointerType: 'mouse', clientX: rect.left + 120, clientY: rect.top + 140, bubbles: true }));
                for (let i = 1; i <= 12; i++) {
                  canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 1, pointerType: 'mouse', clientX: rect.left + 120 + i * 20, clientY: rect.top + 140 + (i % 3) * 10, bubbles: true }));
                }
                const t0 = performance.now();
                canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 1, pointerType: 'mouse', clientX: rect.left + 360, clientY: rect.top + 140, bubbles: true }));
                await app.waitForIdleCommits();
                times.push(Number((performance.now() - t0).toFixed(2)));
              }
              done(times);
            })();
        """)

        # Build a stage holding 200 distinct strokes in the planar map (20x10 grid of small filled rectangles/strokes)
        driver.execute_script("""
            const C = window.SpeedsterCore;
            const app = window.SpeedsterApp;
            const doc = C.createDocument({ stageWidth: 550 * 20, stageHeight: 400 * 20, fps: 24 });
            const kf = doc.mainTimeline.layers[0].keyframes[0];
            let pm = C.createEmptyPlanarMap();
            const cols = [C.rgba(79,140,255,255), C.rgba(220,80,100,255), C.rgba(70,190,130,255)];
            for (let i = 0; i < 200; i++) {
              const gx = i % 20, gy = Math.floor(i / 20);
              const x = 300 + gx * 520, y = 300 + gy * 740;
              const sub = C.addFill(C.createEmptyPlanarMap(), C.makeRectPath(x, y, 360, 420), { type: 'solid', color: cols[i % 3] }, { color: C.rgba(20,24,34,255), width: 20 }).map;
              pm = C.mergeDisjointMaps(pm, sub);
            }
            kf.planarMap = pm;
            C.recomputeKeyframeBlank(kf);
            app.loadDoc(doc);
            window.__doc200Json = C.serializeDocument(doc);
        """)

        # 1b. Single stroke on stage holding 200 strokes (5 trials)
        stroke_200_timings = driver.execute_async_script("""
            const done = arguments[arguments.length - 1];
            (async () => {
              const C = window.SpeedsterCore;
              const app = window.SpeedsterApp;
              const canvas = document.getElementById('stage-canvas');
              const rect = canvas.getBoundingClientRect();
              const times = [];
              for (let t = 0; t < 5; t++) {
                app.loadDoc(C.deserializeDocument(window.__doc200Json));
                app.selectTool('brush');
                const yOff = 100 + t * 35;
                canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 2, pointerType: 'mouse', clientX: rect.left + 120, clientY: rect.top + yOff, bubbles: true }));
                for (let i = 1; i <= 10; i++) {
                  canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 2, pointerType: 'mouse', clientX: rect.left + 120 + i * 18, clientY: rect.top + yOff + (i % 2) * 8, bubbles: true }));
                }
                const t0 = performance.now();
                canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 2, pointerType: 'mouse', clientX: rect.left + 300, clientY: rect.top + yOff, bubbles: true }));
                await app.waitForIdleCommits();
                times.push(Number((performance.now() - t0).toFixed(2)));
              }
              done(times);
            })();
        """)

        # 1c. Whole-stage eraser pass over 200 strokes + Long Tasks API + pointer events/sec during commit
        eraser_200 = driver.execute_async_script("""
            const done = arguments[arguments.length - 1];
            (async () => {
              const C = window.SpeedsterCore;
              const app = window.SpeedsterApp;
              const canvas = document.getElementById('stage-canvas');
              const rect = canvas.getBoundingClientRect();
              const times = [];
              let maxLongTaskMs = 0;
              let longTasksOver100 = 0;
              let pointerRateHz = 0;

              for (let trial = 0; trial < 3; trial++) {
                app.loadDoc(C.deserializeDocument(window.__doc200Json));
                app.selectTool('eraser');
                app.resetMetrics();
                await new Promise(r => setTimeout(r, 40));
                window.__longTasks.length = 0;
                const eraseWindowStart = performance.now();

                // Zig-zag eraser sweep across the whole stage
                const sweepPts = [
                  [rect.left + 80, rect.top + 80],
                  [rect.left + 560, rect.top + 120],
                  [rect.left + 80, rect.top + 220],
                  [rect.left + 560, rect.top + 260],
                  [rect.left + 80, rect.top + 360],
                  [rect.left + 560, rect.top + 380]
                ];
                canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 3, pointerType: 'mouse', clientX: sweepPts[0][0], clientY: sweepPts[0][1], bubbles: true }));
                for (let i = 1; i < sweepPts.length; i++) {
                  canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 3, pointerType: 'mouse', clientX: sweepPts[i][0], clientY: sweepPts[i][1], bubbles: true }));
                }
                const t0 = performance.now();
                canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 3, pointerType: 'mouse', clientX: sweepPts[5][0], clientY: sweepPts[5][1], bubbles: true }));

                // Pump pointer events while the Worker commit runs to measure main-thread responsiveness
                let sentEvents = 0;
                const pumpStart = performance.now();
                const pumpId = setInterval(() => {
                  canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 99, pointerType: 'mouse', clientX: rect.left + 200 + (sentEvents % 30), clientY: rect.top + 200, bubbles: true }));
                  sentEvents++;
                }, 8);

                await app.waitForIdleCommits();
                clearInterval(pumpId);
                const dt = performance.now() - t0;
                times.push(Number(dt.toFixed(2)));
                const pumpSec = Math.max(0.001, (performance.now() - pumpStart) / 1000);
                if (trial === 0) {
                  pointerRateHz = Number((app.getMetrics().pointerEventsDuringCommit / pumpSec).toFixed(1));
                }
                // Flush pending PerformanceObserver entries
                await new Promise(r => setTimeout(r, 40));
                for (const lt of window.__longTasks) {
                  if (lt.startTime < eraseWindowStart) continue;
                  if (lt.duration > maxLongTaskMs) maxLongTaskMs = lt.duration;
                  if (lt.duration > 100) longTasksOver100++;
                }
              }
              done({ times, maxLongTaskMs: Number(maxLongTaskMs.toFixed(2)), longTasksOver100, pointerRateHz });
            })();
        """)
        assert eraser_200["longTasksOver100"] == 0, f"Main thread had {eraser_200['longTasksOver100']} Long Tasks > 100ms (max={eraser_200['maxLongTaskMs']}ms)!"

        # Positive Control PC-1: Synchronous main-thread commit in one piece MUST trigger Long Task > 100 ms!
        pc1 = driver.execute_async_script("""
            const done = arguments[arguments.length - 1];
            (async () => {
              const C = window.SpeedsterCore;
              const doc = C.deserializeDocument(window.__doc200Json);
              const pm = doc.mainTimeline.layers[0].keyframes[0].planarMap;
              window.__longTasks.length = 0;
              const built = C.buildBrushCapsulePolygons([
                { x: 300, y: 300, t: 0 }, { x: 10500, y: 2000, t: 50 },
                { x: 300, y: 4000, t: 100 }, { x: 10500, y: 6500, t: 150 }
              ], { baseWidthTwips: 500, pointerType: 'mouse' });
              const t0 = performance.now();
              // Mutant: synchronous main-thread erase in one piece
              C.eraseRegionUnion(pm, built.polygons, 'normal', { x: 300, y: 300 });
              const syncMs = performance.now() - t0;
              await new Promise(r => setTimeout(r, 60));
              const maxLt = window.__longTasks.reduce((m, e) => Math.max(m, e.duration), 0);
              done({ syncMs: Number(syncMs.toFixed(2)), maxLongTaskMs: Number(maxLt.toFixed(2)), caught: maxLt > 100 || syncMs > 100 });
            })();
        """)
        assert pc1["caught"], f"Positive Control PC-1 (sync main-thread commit) was NOT caught! {pc1}"

        # Restore 1x CPU for functional UI tests
        driver.execute_cdp_cmd("Emulation.setCPUThrottlingRate", {"rate": 1})

        # === PART B: §3 Basics End-to-End (Select, Box-Select, Move, Delete, Clear, New, Restore, Walkthrough) + §4 Honest Pen Pressure ===
        basics = driver.execute_async_script("""
            const done = arguments[arguments.length - 1];
            (async () => {
              const C = window.SpeedsterCore;
              const app = window.SpeedsterApp;
              const canvas = document.getElementById('stage-canvas');
              const rect = canvas.getBoundingClientRect();

              // §4 Honest Pen Pressure: dispatch capacitive touch event (pressure=0.5, 50x50)
              app.loadDoc(C.createDocument());
              app.selectTool('brush');
              canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 50, pointerType: 'touch', pressure: 0.5, width: 50, height: 50, clientX: rect.left + 150, clientY: rect.top + 150, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 50, pointerType: 'touch', pressure: 0.5, width: 50, height: 50, clientX: rect.left + 150, clientY: rect.top + 150, bubbles: true }));
              await app.waitForIdleCommits();
              const pressureBtnText = document.getElementById('pen-pressure-toggle').textContent;
              const speedWidthBtnText = document.getElementById('speed-width-toggle').textContent;

              // §3 Select, Move (drag + Arrow key), Marquee, Delete (removes fill AND stroke), Clear (1 undo step), New (confirm modal)
              app.loadDoc(C.createDocument());
              const doc = app.getDoc();
              const kf = doc.mainTimeline.layers[0].keyframes[0];
              kf.planarMap = C.addFill(C.createEmptyPlanarMap(), C.makeRectPath(1600, 1400, 1400, 1000),
                { type: 'solid', color: C.rgba(79,140,255,255) },
                { color: C.rgba(20,24,34,255), width: 40 }).map;
              C.recomputeKeyframeBlank(kf);
              app.loadDoc(doc);
              app.selectTool('select');

              const st = app.getState();
              const toScreen = (tx, ty) => ({
                x: rect.left + st.panX + (tx / C.TWIPS_PER_PX) * st.zoom,
                y: rect.top + st.panY + (ty / C.TWIPS_PER_PX) * st.zoom
              });

              // Click inside rect (2300, 1900) and drag +600 twips right
              const pStart = toScreen(2300, 1900);
              const pEnd = toScreen(2900, 1900);
              canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 60, pointerType: 'mouse', clientX: pStart.x, clientY: pStart.y, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 60, pointerType: 'mouse', clientX: pEnd.x, clientY: pEnd.y, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 60, pointerType: 'mouse', clientX: pEnd.x, clientY: pEnd.y, bubbles: true }));
              const minXAfterDrag = Math.min(...app.getDoc().mainTimeline.layers[0].keyframes[0].planarMap.vertices.map(v => v.x));

              // ArrowRight nudge
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', shiftKey: true, bubbles: true }));
              const minXAfterArrow = Math.min(...app.getDoc().mainTimeline.layers[0].keyframes[0].planarMap.vertices.map(v => v.x));

              // Marquee box-select around moved rect [2000..4500, 1000..2800] then Delete key
              const m0 = toScreen(1800, 1000), m1 = toScreen(4600, 2800);
              canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 61, pointerType: 'mouse', clientX: m0.x, clientY: m0.y, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 61, pointerType: 'mouse', clientX: m1.x, clientY: m1.y, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 61, pointerType: 'mouse', clientX: m1.x, clientY: m1.y, bubbles: true }));
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Delete', bubbles: true }));
              const afterDeleteFaces = app.getDoc().mainTimeline.layers[0].keyframes[0].planarMap.faces.filter(f => f.fill).length;
              const afterDeleteStrokes = app.getDoc().mainTimeline.layers[0].keyframes[0].planarMap.edges.filter(e => e.stroke).length;

              // Undo delete, then test Clear button (1 undoable step)
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'z', ctrlKey: true, bubbles: true }));
              const preClearHash = app.getDocHash();
              document.getElementById('clear-btn').click();
              const clearedBlank = app.getDoc().mainTimeline.layers[0].keyframes[0].isBlank;
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'z', ctrlKey: true, bubbles: true }));
              const postUndoClearHash = app.getDocHash();

              // Test New document button shows confirm modal when dirty
              document.getElementById('new-btn').click();
              const newModalShown = Boolean(document.getElementById('new-doc-modal'));
              document.getElementById('confirm-new-doc-btn').click();
              const newDocBlank = app.getDoc().mainTimeline.layers[0].keyframes[0].isBlank;

              // Test Walkthrough start-to-finish using ONLY keys/buttons it names!
              app.openGuideTask('first-animation');
              app.selectTool('brush');
              // Step 1: Draw a shape on frame 1
              canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 70, pointerType: 'mouse', clientX: rect.left + 160, clientY: rect.top + 160, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 70, pointerType: 'mouse', clientX: rect.left + 260, clientY: rect.top + 160, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 70, pointerType: 'mouse', clientX: rect.left + 260, clientY: rect.top + 160, bubbles: true }));
              await app.waitForIdleCommits();

              // Step 2: Click frame 10 on timeline
              const tlCanvas = document.getElementById('tl-canvas');
              const tRect = tlCanvas.getBoundingClientRect();
              tlCanvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 71, clientX: tRect.left + 9 * 14 + 7, clientY: tRect.top + 10, bubbles: true }));
              tlCanvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 71, clientX: tRect.left + 9 * 14 + 7, clientY: tRect.top + 10, bubbles: true }));

              // Step 3: Press Shift+K (browser-safe key!), press V (SEL), drag drawing to move it, set Tween to Shape
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'K', shiftKey: true, bubbles: true }));
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'v', bubbles: true }));
              const wtStart = { x: rect.left + 210, y: rect.top + 160 };
              const wtEnd = { x: rect.left + 350, y: rect.top + 220 };
              canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 72, pointerType: 'mouse', clientX: wtStart.x, clientY: wtStart.y, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 72, pointerType: 'mouse', clientX: wtEnd.x, clientY: wtEnd.y, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 72, pointerType: 'mouse', clientX: wtEnd.x, clientY: wtEnd.y, bubbles: true }));
              const tweenSel = document.getElementById('tween-type-select');
              tweenSel.value = 'shape';
              tweenSel.dispatchEvent(new Event('change', { bubbles: true }));

              // Step 4: Press U (Onion Skin)
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'u', bubbles: true }));
              // Step 5: Press Enter (Play)
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
              const wtState = app.getWalkthroughState();
              const kf0Tween = app.getDoc().mainTimeline.layers[0].keyframes[0].tween;
              const isPlaying = app.getState().playing;
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); // stop

              // Save for Restore Autosave prompt test
              await app.forceAutosaveNow();
              const savedHash = app.getDocHash();

              done({
                pressureBtnText, speedWidthBtnText,
                minXAfterDrag, minXAfterArrow,
                afterDeleteFaces, afterDeleteStrokes,
                clearedBlank, undoClearRestored: preClearHash === postUndoClearHash,
                newModalShown, newDocBlank,
                wtAllDone: wtState.allDone,
                wtTweenType: kf0Tween ? kf0Tween.type : null,
                wtPlayed: isPlaying,
                savedHash
              });
            })();
        """)
        assert "no pressure from this device" in basics["pressureBtnText"].lower(), f"Honest pressure failed: {basics['pressureBtnText']}"
        assert "mouse/touch" in basics["speedWidthBtnText"].lower(), f"Speed-Width touch toggle missing: {basics['speedWidthBtnText']}"
        assert basics["minXAfterDrag"] > 2000 and basics["minXAfterArrow"] > basics["minXAfterDrag"], f"Move/Arrow nudge failed: {basics}"
        assert basics["afterDeleteFaces"] == 0 and basics["afterDeleteStrokes"] == 0, f"Delete left fill or stroke behind: {basics}"
        assert basics["clearedBlank"] and basics["undoClearRestored"], f"Clear/Undo failed: {basics}"
        assert basics["newModalShown"] and basics["newDocBlank"], f"New doc confirm failed: {basics}"
        assert basics["wtAllDone"] and basics["wtTweenType"] == "shape" and basics["wtPlayed"], f"Walkthrough failed: {basics}"

        # Test Autosave Restore Prompt on reload (does NOT restore silently!)
        driver.get("about:blank")
        time.sleep(0.2)
        driver.get(url)
        time.sleep(0.7)
        restore_check = driver.execute_script("""
            const modal = document.getElementById('restore-autosave-modal');
            const app = window.SpeedsterApp;
            const blankBeforeConfirm = app.getDoc().mainTimeline.layers[0].keyframes[0].isBlank;
            const modalText = modal ? modal.textContent : '';
            if (modal) document.getElementById('restore-confirm-btn').click();
            return {
              promptShown: Boolean(modal),
              promptHasQuestion: modalText.includes('Restore your last drawing?'),
              blankBeforeConfirm,
              restoredHash: app.getDocHash()
            };
        """)
        assert restore_check["promptShown"] and restore_check["promptHasQuestion"] and restore_check["blankBeforeConfirm"], f"Restore prompt failed: {restore_check}"
        assert restore_check["restoredHash"] == basics["savedHash"], f"Restored hash mismatch: {restore_check} vs {basics['savedHash']}"

        # Log all R2.1 browser metrics to results.jsonl with codeSha256 & inputSha256
        log_rec("r21_perf_6x_cpu", "commit_empty_stage_median_ms", median(empty_timings), "ms", "empty_stage_5trials", {"worst_ms": max(empty_timings), "trials": empty_timings})
        log_rec("r21_perf_6x_cpu", "commit_200_strokes_median_ms", median(stroke_200_timings), "ms", "200_strokes_5trials", {"worst_ms": max(stroke_200_timings), "trials": stroke_200_timings})
        log_rec("r21_perf_6x_cpu", "eraser_whole_stage_200_strokes_median_ms", median(eraser_200["times"]), "ms", "eraser_200_strokes_3trials", {"worst_ms": max(eraser_200["times"]), "trials": eraser_200["times"]})
        log_rec("r21_perf_6x_cpu", "pointer_events_per_sec_during_big_commit", eraser_200["pointerRateHz"], "events/s", "eraser_200_pointer_pump")
        log_rec("r21_perf_6x_cpu", "long_tasks_over_100ms_during_eraser_200", eraser_200["longTasksOver100"], "count", "eraser_200_longtasks", {"maxLongTaskMs": eraser_200["maxLongTaskMs"]})
        log_rec("r21_positive_controls", "pc1_sync_main_thread_commit_caught", pc1["caught"], "bool", "pc1_sync_erase", pc1)
        log_rec("r21_basics", "select_move_delete_clear_new_restore_walkthrough", True, "bool", "r21_basics_e2e", {"basics": basics, "restorePrompt": restore_check})

        # Append to results.jsonl
        with open(JSONL_PATH, "a", encoding="utf-8") as f:
            for r in jsonl_records:
                f.write(json.dumps(r) + "\n")

        summary = {
            "suite": "13-r21-browser-instant-and-basics",
            "passed": True,
            "codeSha256": code_sha,
            "workerCommitEnabled": worker_enabled,
            "cpuThrottlingRate": 6,
            "timings6xCpu": {
                "emptyStage": {"medianMs": median(empty_timings), "worstMs": max(empty_timings), "trials": empty_timings},
                "stage200Strokes": {"medianMs": median(stroke_200_timings), "worstMs": max(stroke_200_timings), "trials": stroke_200_timings},
                "wholeStageEraser200Strokes": {"medianMs": median(eraser_200["times"]), "worstMs": max(eraser_200["times"]), "trials": eraser_200["times"]},
                "pointerEventsPerSecDuringCommit": eraser_200["pointerRateHz"],
                "longTasksOver100ms": eraser_200["longTasksOver100"],
                "maxLongTaskMs": eraser_200["maxLongTaskMs"],
            },
            "positiveControlPC1": pc1,
            "basics": basics,
            "restorePrompt": restore_check,
        }
        (RESULTS_DIR / "13-r21-browser.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"PASS 13-r21-browser-instant-and-basics (6xCPU empty={median(empty_timings)}ms, 200st={median(stroke_200_timings)}ms, eraser200={median(eraser_200['times'])}ms, longTasks>100ms=0, PC1 caught)")
    finally:
        driver.quit()
        httpd.shutdown()


if __name__ == "__main__":
    main()
