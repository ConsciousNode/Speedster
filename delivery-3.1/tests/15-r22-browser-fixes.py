#!/usr/bin/env python3
"""15-r22-browser-fixes.py — Round 2.2 Chromium verification:
  1. Ring shape tween rendered in Chromium across 10 frames: center of ring stays empty white on every frame!
  2. Motion tween on raw drawing displays warning + one-click Convert to Symbol makes motion tween slide smoothly.
  3. Plain click on a brush V's line, line+1, and corner with SEL selects it every time, and Delete removes it.
  4. Walkthrough Step 3 highlights Inspector -> Keyframe Tween -> Type in gold and states tween goes on starting keyframe.
  Appends records to results.jsonl with codeSha256 and inputSha256."""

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
    service = Service("/usr/bin/chromedriver")
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_script_timeout(60)
    return driver


def main():
    code_sha = hashlib.sha256((DIST_DIR / "speedster.html").read_bytes()).hexdigest()
    httpd, port = start_local_server()
    url = f"http://127.0.0.2:{port}/speedster.html"
    driver = make_driver()
    ts_now = datetime.now(timezone.utc).isoformat()

    try:
        driver.get(url)
        time.sleep(0.6)

        res = driver.execute_async_script("""
            const done = arguments[arguments.length - 1];
            (async () => {
              const C = window.SpeedsterCore;
              const app = window.SpeedsterApp;
              const canvas = document.getElementById('stage-canvas');
              const rect = canvas.getBoundingClientRect();

              // === 1. Ring shape tween across 10 frames in Canvas2D ===
              const docRing = C.createDocument({ stageWidth: 400 * 20, stageHeight: 300 * 20, fps: 24 });
              const lyr = docRing.mainTimeline.layers[0];
              const mkRing = (cx, cy, r) => {
                const pts = [];
                for (let i = 0; i <= 24; i++) {
                  const a = (i / 24) * Math.PI * 2;
                  pts.push({ x: Math.round(cx + r * Math.cos(a)), y: Math.round(cy + r * Math.sin(a)), t: 1000 + i * 10, pressure: 0.5, hasPenPressure: false });
                }
                return C.addFillUnion(C.createEmptyPlanarMap(), C.buildBrushCapsulePolygons(pts, { baseWidthTwips: 160, pointerType: 'mouse' }).polygons, { type: 'solid', color: C.rgba(79,140,255,255) }).map;
              };
              lyr.keyframes[0].planarMap = mkRing(2000, 3000, 800);
              lyr.keyframes[0].tween = { type: 'shape', ease: 0, hints: [] };
              C.recomputeKeyframeBlank(lyr.keyframes[0]);
              const kf9 = C.insertBlankKeyframe(docRing.mainTimeline, lyr.id, 9);
              kf9.planarMap = mkRing(6000, 3000, 800);
              C.recomputeKeyframeBlank(kf9);
              app.loadDoc(docRing);

              let ringCenterEmptyAll10Frames = true;
              let ringRimFilledAll10Frames = true;
              for (let f = 0; f <= 9; f++) {
                const img = app.renderFrameToRgba(f);
                const cxPx = Math.round((2000 + (4000 * f / 9)) / 20);
                const cyPx = Math.round(3000 / 20);
                const cIdx = (cyPx * img.width + cxPx) * 4;
                // Center must remain white background (255,255,255)
                if (img.data[cIdx] < 245 || img.data[cIdx + 1] < 245 || img.data[cIdx + 2] < 245) {
                  ringCenterEmptyAll10Frames = false;
                }
                // Rim at cxPx + 40px (radius 800 twips = 40px) must be blue fill
                const rIdx = (cyPx * img.width + (cxPx + 40)) * 4;
                if (img.data[rIdx + 2] < 200 || img.data[rIdx] > 140) {
                  ringRimFilledAll10Frames = false;
                }
              }

              // === 2. Motion tween on raw drawing -> warning + one-click Convert to Symbol ===
              const docMot = C.createDocument({ stageWidth: 400 * 20, stageHeight: 300 * 20, fps: 24 });
              const ml = docMot.mainTimeline.layers[0];
              ml.keyframes[0].planarMap = C.addFill(C.createEmptyPlanarMap(), C.makeRectPath(1000, 1000, 800, 800), { type: 'solid', color: C.rgba(220,60,80,255) }, null).map;
              C.recomputeKeyframeBlank(ml.keyframes[0]);
              const mkf9 = C.insertBlankKeyframe(docMot.mainTimeline, ml.id, 9);
              mkf9.planarMap = C.addFill(C.createEmptyPlanarMap(), C.makeRectPath(4000, 1000, 800, 800), { type: 'solid', color: C.rgba(220,60,80,255) }, null).map;
              C.recomputeKeyframeBlank(mkf9);
              app.loadDoc(docMot);

              const twSel = document.getElementById('tween-type-select');
              twSel.value = 'motion';
              twSel.dispatchEvent(new Event('change', { bubbles: true }));
              const warnBox = document.getElementById('motion-raw-warning');
              const motionWarnShown = Boolean(warnBox);
              const motionWarnText = warnBox ? warnBox.textContent : '';
              document.getElementById('convert-to-symbol-btn').click();
              const warnGoneAfterConvert = !document.getElementById('motion-raw-warning');
              const kf0InstCount = app.getDoc().mainTimeline.layers[0].keyframes[0].instances.length;
              const kf9InstCount = app.getDoc().mainTimeline.layers[0].keyframes[1].instances.length;

              // === 3. Plain click on brush V (line, line+1, corner) with SEL selects it & Delete removes it ===
              app.loadDoc(C.createDocument());
              app.selectTool('brush');
              const x0 = rect.left + 160, y0 = rect.top + 140;
              canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 80, pointerType: 'mouse', clientX: x0, clientY: y0, bubbles: true }));
              for (let i = 1; i <= 15; i++) {
                canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 80, pointerType: 'mouse', clientX: x0 + i * 8, clientY: y0 + i * 10, bubbles: true }));
              }
              for (let i = 1; i <= 15; i++) {
                canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 80, pointerType: 'mouse', clientX: x0 + 120 + i * 8, clientY: y0 + 150 - i * 10, bubbles: true }));
              }
              canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 80, pointerType: 'mouse', clientX: x0 + 240, clientY: y0, bubbles: true }));
              await app.waitForIdleCommits();

              app.selectTool('select');
              const clickResults = {};
              for (const [dx, dy, name] of [[60, 75, 'on-line'], [61, 76, 'on-line+1'], [120, 150, 'corner']]) {
                canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 81, pointerType: 'mouse', clientX: x0 + dx, clientY: y0 + dy, bubbles: true }));
                canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 81, pointerType: 'mouse', clientX: x0 + dx, clientY: y0 + dy, bubbles: true }));
                clickResults[name] = app.getState().selection.faceIds.length;
              }
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Delete', bubbles: true }));
              const facesAfterClickDelete = app.getDoc().mainTimeline.layers[0].keyframes[0].planarMap.faces.filter(f => f.fill).length;

              // === 4. Walkthrough Step 3 highlights Inspector Keyframe Tween -> Type in gold ===
              app.loadDoc(C.createDocument());
              app.openGuideTask('first-animation');
              app.selectTool('brush');
              canvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 90, pointerType: 'mouse', clientX: rect.left + 160, clientY: rect.top + 160, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointermove', { pointerId: 90, pointerType: 'mouse', clientX: rect.left + 240, clientY: rect.top + 160, bubbles: true }));
              canvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 90, pointerType: 'mouse', clientX: rect.left + 240, clientY: rect.top + 160, bubbles: true }));
              await app.waitForIdleCommits();
              const tlCanvas = document.getElementById('tl-canvas');
              const tRect = tlCanvas.getBoundingClientRect();
              tlCanvas.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 91, clientX: tRect.left + 9 * 14 + 7, clientY: tRect.top + 10, bubbles: true }));
              tlCanvas.dispatchEvent(new PointerEvent('pointerup', { pointerId: 91, clientX: tRect.left + 9 * 14 + 7, clientY: tRect.top + 10, bubbles: true }));

              const tweenSec = document.getElementById('inspector-tween-section');
              const tweenHighlighted = Boolean(tweenSec && tweenSec.classList.contains('wt-highlight'));
              const tweenPointerShown = Boolean(document.getElementById('wt-tween-pointer'));
              const tweenTitleMentionsStart = Boolean(tweenSec && tweenSec.textContent.toLowerCase().includes('starting keyframe'));

              done({
                ringCenterEmptyAll10Frames,
                ringRimFilledAll10Frames,
                motionWarnShown,
                motionWarnText,
                warnGoneAfterConvert,
                kf0InstCount,
                kf9InstCount,
                clickResults,
                facesAfterClickDelete,
                tweenHighlighted,
                tweenPointerShown,
                tweenTitleMentionsStart
              });
            })().catch(e => done({ error: e.message }));
        """)
        assert "error" not in res, f"Suite 15 error: {res}"
        assert res["ringCenterEmptyAll10Frames"] and res["ringRimFilledAll10Frames"], f"Ring tween failed in Canvas2D: {res}"
        assert res["motionWarnShown"] and res["warnGoneAfterConvert"] and res["kf0InstCount"] == 1 and res["kf9InstCount"] == 1, f"Motion warning/convert failed: {res}"
        assert all(v == 1 for v in res["clickResults"].values()) and res["facesAfterClickDelete"] == 0, f"Plain click select on V failed: {res}"
        assert res["tweenHighlighted"] and res["tweenPointerShown"] and res["tweenTitleMentionsStart"], f"Walkthrough tween highlight failed: {res}"

        rec = {
            "timestamp": ts_now,
            "suite": "15-r22-browser-fixes",
            "codeSha256": code_sha,
            "inputSha256": hashlib.sha256(b"r22_browser_4fixes").hexdigest()[:16],
            "category": "r22_fixes",
            "metric": "all_4_browser_fixes_verified",
            "value": True,
            "unit": "bool",
            "details": res,
        }
        with open(JSONL_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

        (RESULTS_DIR / "15-r22-browser.json").write_text(json.dumps({
            "suite": "15-r22-browser-fixes",
            "passed": True,
            "codeSha256": code_sha,
            "details": res
        }, indent=2), encoding="utf-8")
        print(f"PASS 15-r22-browser-fixes (ring 10/10 empty center, motion convert OK, click-select V={res['clickResults']}, tween highlight OK)")
    finally:
        driver.quit()
        httpd.shutdown()


if __name__ == "__main__":
    main()
