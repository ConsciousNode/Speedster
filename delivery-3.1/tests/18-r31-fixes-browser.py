#!/usr/bin/env python3
"""18-r31-fixes-browser.py — Round 3.1 real-Chromium file:// verification suite:
  1. Fix 1 (Clip symbol frame parity): real studio #stage-canvas at 100% zoom vs
     real exported player #stage-canvas across every frame (0..23) with:
       - clip arriving on frame 5
       - clip carrying on across a keyframe with the same id
       - clip leaving (gap keyframe) and coming back (restarts at inner frame 0)
       - nested clip inside another symbol
  2. Fix 2 (Studio CSP + zero network requests on Open):
       - Studio inline Blob Web Worker still runs on file:// under CSP
       - Studio CSP blocks fetch() with securitypolicyviolation
       - Opening an HTML file AND a JSON file containing an http: bitmap URL
         via #file-open-json makes zero network requests and shows a plain error
  3. Fix 4 (Failed export must not save a file):
       - Corrupting stageWidth disables both #share-save-btn and #share-send-btn,
         displays Error: in #share-size-val, and prevents any download/share
       - Fixing stageWidth re-enables both buttons
  4. Fix 5 (Space on focused button in exported player):
       - Focusing #ctrl-mute while playing and pressing Space toggles mute
         and does NOT pause playback
       - Blurring #ctrl-mute and pressing Space pauses playback
"""

import hashlib
import json
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

TESTS_DIR = Path(__file__).resolve().parent
DIST_DIR = TESTS_DIR.parent
RESULTS_DIR = TESTS_DIR / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
JSONL_PATH = DIST_DIR / "results.jsonl"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def make_driver(width=1280, height=800):
    opts = Options()
    opts.binary_location = "/usr/bin/chromium"
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument(f"--window-size={width},{height}")
    opts.set_capability("goog:loggingPrefs", {"browser": "ALL", "performance": "ALL"})
    service = Service("/usr/bin/chromedriver")
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_script_timeout(60)
    return driver


def append_jsonl(records):
    with open(JSONL_PATH, "a", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, sort_keys=True) + "\n")


BUILD_CLIP_DOC_JS = r"""
const C = window.SpeedsterCore;

function makeSquarePath(x, y, w, h) {
  return [
    { type: 'line', x0: x, y0: y, x1: x + w, y1: y },
    { type: 'line', x0: x + w, y0: y, x1: x + w, y1: y + h },
    { type: 'line', x0: x + w, y0: y + h, x1: x, y1: y + h },
    { type: 'line', x0: x, y0: y + h, x1: x, y1: y }
  ];
}

function tMat(tx, ty) {
  return { a: C.FIXED_ONE, b: 0, c: 0, d: C.FIXED_ONE, tx: Math.round(tx), ty: Math.round(ty) };
}

// 6 distinct colors for clip frames 0..5
const PALETTE = [
  [220, 40, 40],   // 0: red
  [40, 190, 60],   // 1: green
  [40, 100, 230],  // 2: blue
  [230, 190, 30],  // 3: yellow
  [180, 50, 220],  // 4: purple
  [30, 200, 210]   // 5: cyan
];

function makeColorCycleClip(doc, name) {
  const sym = C.createSymbol(doc, name, 'clip');
  sym.timeline.totalFrames = 6;
  const lyr = sym.timeline.layers[0];
  for (let f = 0; f < 6; f++) {
    const kf = f === 0 ? lyr.keyframes[0] : C.insertBlankKeyframe(sym.timeline, lyr.id, f);
    const [r, g, b] = PALETTE[f];
    kf.objects.push({
      id: 'sq_' + name + '_' + f,
      paths: [makeSquarePath(0, 0, 1200, 1200)],
      fill: { type: 'solid', color: C.rgba(r, g, b, 255) },
      stroke: null,
      matrix: C.identityMatrix()
    });
    kf.isBlank = false;
  }
  return sym;
}

const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
doc.mainTimeline.totalFrames = 24;
doc.grid.visible = false;

const clipSym = makeColorCycleClip(doc, 'ColorCycleClip');

// Layer 0 (top-left quadrant: x=200, y=200 -> px 10..70, 10..70): arrives on frame 5
const lyrArrive = doc.mainTimeline.layers[0];
lyrArrive.name = 'ClipArriveF5';
const kfArrive5 = C.insertBlankKeyframe(doc.mainTimeline, lyrArrive.id, 5);
const instArrive = C.createSymbolInstance(doc, clipSym.id, tMat(200, 200));
instArrive.id = 'inst_arrive';
kfArrive5.instances.push(instArrive);
kfArrive5.isBlank = false;

// Layer 1 (top-right quadrant: x=2000, y=200 -> px 100..160, 10..70): carries on across kf 8 with SAME id
const lyrCarry = C.createLayer(doc, 'ClipCarryKf8', 'normal', null);
doc.mainTimeline.layers.push(lyrCarry);
const instCarry0 = C.createSymbolInstance(doc, clipSym.id, tMat(2000, 200));
instCarry0.id = 'inst_carry';
lyrCarry.keyframes[0].instances.push(instCarry0);
lyrCarry.keyframes[0].isBlank = false;
const kfCarry8 = C.insertBlankKeyframe(doc.mainTimeline, lyrCarry.id, 8);
const instCarry8 = C.createSymbolInstance(doc, clipSym.id, tMat(2000, 200));
instCarry8.id = 'inst_carry';
kfCarry8.instances.push(instCarry8);
kfCarry8.isBlank = false;

// Layer 2 (bottom-left quadrant: x=200, y=2000 -> px 10..70, 100..160): leaves on kf 6, returns on kf 12
const lyrGap = C.createLayer(doc, 'ClipGapKf6Return12', 'normal', null);
doc.mainTimeline.layers.push(lyrGap);
const instGap0 = C.createSymbolInstance(doc, clipSym.id, tMat(200, 2000));
instGap0.id = 'inst_gap';
lyrGap.keyframes[0].instances.push(instGap0);
lyrGap.keyframes[0].isBlank = false;
C.insertBlankKeyframe(doc.mainTimeline, lyrGap.id, 6);
const kfGap12 = C.insertBlankKeyframe(doc.mainTimeline, lyrGap.id, 12);
const instGap12 = C.createSymbolInstance(doc, clipSym.id, tMat(200, 2000));
instGap12.id = 'inst_gap';
kfGap12.instances.push(instGap12);
kfGap12.isBlank = false;

// Layer 3 (bottom-right quadrant: x=2000, y=2000 -> px 100..160, 100..160): nested clip inside outer graphic symbol
const outerSym = C.createSymbol(doc, 'OuterHolder', 'graphic');
outerSym.timeline.totalFrames = 24;
const outerLyr = outerSym.timeline.layers[0];
const innerKf3 = C.insertBlankKeyframe(outerSym.timeline, outerLyr.id, 3);
const instNested3 = C.createSymbolInstance(doc, clipSym.id, tMat(0, 0));
instNested3.id = 'inst_nested';
innerKf3.instances.push(instNested3);
innerKf3.isBlank = false;
const innerKf9 = C.insertBlankKeyframe(outerSym.timeline, outerLyr.id, 9);
const instNested9 = C.createSymbolInstance(doc, clipSym.id, tMat(0, 0));
instNested9.id = 'inst_nested';
innerKf9.instances.push(instNested9);
innerKf9.isBlank = false;

const lyrNested = C.createLayer(doc, 'ClipNested', 'normal', null);
doc.mainTimeline.layers.push(lyrNested);
const instOuter = C.createSymbolInstance(doc, outerSym.id, tMat(2000, 2000));
instOuter.id = 'inst_outer';
lyrNested.keyframes[0].instances.push(instOuter);
lyrNested.keyframes[0].isBlank = false;

window.SpeedsterApp.loadDoc(doc);
const st = window.SpeedsterApp.getState();
st.zoom = 1;
st.panX = 20;
st.panY = 20;
st.onionEnabled = false;
st.doc.grid.visible = false;

const exportHtml = window.SpeedsterApp.buildExportHtml({ title: 'Clip Parity Test', author: 'Test', loop: false });

const stageFrames = [];
const canvas = document.getElementById('stage-canvas');
const ctx = canvas.getContext('2d');
for (let f = 0; f < 24; f++) {
  st.currentFrame = f;
  window.SpeedsterApp.renderStage();
  const img = ctx.getImageData(20, 20, 320, 240);
  const samplePx = (px, py) => {
    const idx = (py * 320 + px) * 4;
    return [img.data[idx], img.data[idx + 1], img.data[idx + 2]];
  };
  stageFrames.push({
    frame: f,
    b64: C.bytesToBase64(new Uint8Array(img.data)),
    arrive: samplePx(40, 40),
    carry: samplePx(130, 40),
    gap: samplePx(40, 130),
    nested: samplePx(130, 130)
  });
}

return { exportHtml, stageFrames, palette: PALETTE };
"""


def main():
    studio_path = DIST_DIR / "speedster.html"
    studio_bytes = studio_path.read_bytes()
    code_sha = sha256_bytes(studio_bytes)
    studio_url = studio_path.resolve().as_uri()

    summary = {
        "suite": "18-r31-fixes-browser",
        "passed": False,
        "codeSha256": code_sha,
        "checks": {},
    }
    jsonl_records = []

    driver = make_driver(1280, 800)
    tmp_dir = Path(tempfile.mkdtemp(prefix="speedster-r31-fixes-"))
    try:
        # -------------------------------------------------------------------
        # Check 1 (Fix 1): Real studio #stage-canvas vs real player #stage-canvas
        #                  clip symbol parity across all 24 frames
        # -------------------------------------------------------------------
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False
        })
        driver.get(studio_url)
        time.sleep(0.35)

        clip_res = driver.execute_script(BUILD_CLIP_DOC_JS)
        palette = clip_res["palette"]
        white = [255, 255, 255]

        # Verify the clip timeline rule directly on the studio's real #stage-canvas!
        for sf in clip_res["stageFrames"]:
            f = sf["frame"]
            # 1) clip_arrive: absent on 0..4, starts at 0 on frame 5
            exp_arrive = white if f < 5 else palette[(f - 5) % 6]
            assert sf["arrive"] == exp_arrive, f"Studio frame {f} clip_arrive={sf['arrive']} != {exp_arrive}"
            # 2) clip_carry: carries on across kf 8 with same id -> always f % 6
            exp_carry = palette[f % 6]
            assert sf["carry"] == exp_carry, f"Studio frame {f} clip_carry={sf['carry']} != {exp_carry}"
            # 3) clip_gap: 0..5 -> f%6; 6..11 -> absent; 12..23 -> (f-12)%6
            if f < 6:
                exp_gap = palette[f % 6]
            elif f < 12:
                exp_gap = white
            else:
                exp_gap = palette[(f - 12) % 6]
            assert sf["gap"] == exp_gap, f"Studio frame {f} clip_gap={sf['gap']} != {exp_gap}"
            # 4) clip_nested: absent on 0..2; arrives at outer frame 3 and carries across inner kf 9 -> (f-3)%6
            exp_nested = white if f < 3 else palette[(f - 3) % 6]
            assert sf["nested"] == exp_nested, f"Studio frame {f} clip_nested={sf['nested']} != {exp_nested}"

        # Write exported player HTML and compare its real #stage-canvas at 320x240 pixel-for-pixel!
        clip_html_path = tmp_dir / "clip-parity.html"
        clip_html_path.write_text(clip_res["exportHtml"], encoding="utf-8")

        # Viewport 344x356 -> vw = 344-24 = 320, vh = 356-116 = 240 -> exact 320x240 player canvas at 1:1 scale
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": 344, "height": 356, "deviceScaleFactor": 1, "mobile": False
        })
        driver.get(clip_html_path.resolve().as_uri())
        ready = driver.execute_async_script("""
          const done = arguments[0];
          (function poll() {
            if (window.SpeedsterPlayer && window.SpeedsterPlayer.isReady()) done(true);
            else setTimeout(poll, 20);
          })();
        """)
        assert ready is True, "Clip parity player failed to become ready"

        player_frames = driver.execute_script("""
          const C = window.SpeedsterCore;
          const canvas = document.getElementById('stage-canvas');
          const ctx = canvas.getContext('2d');
          const out = [];
          for (let f = 0; f < 24; f++) {
            window.SpeedsterPlayer.seekFrame(f);
            const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
            out.push({ frame: f, w: canvas.width, h: canvas.height, b64: C.bytesToBase64(new Uint8Array(img.data)) });
          }
          return out;
        """)

        mismatches = 0
        for sf, pf in zip(clip_res["stageFrames"], player_frames):
            assert pf["w"] == 320 and pf["h"] == 240, f"Unexpected player canvas size: {pf['w']}x{pf['h']}"
            if sha256_str(sf["b64"]) != sha256_str(pf["b64"]):
                mismatches += 1
        assert mismatches == 0, f"Real stage canvas vs player canvas clip parity had {mismatches}/24 mismatches!"

        summary["checks"]["clipStageParity"] = {
            "framesCompared": 24,
            "mismatchedFrames": 0,
            "casesVerified": ["arrive_f5", "carry_across_kf8", "gap_kf6_restart_kf12", "nested_clip_in_symbol"],
        }
        jsonl_records.append({
            "suite": "18-r31-fixes-browser",
            "metric": "clip_real_stage_vs_player_parity",
            "framesCompared": 24,
            "mismatchedFrames": 0,
            "codeSha256": code_sha,
            "inputSha256": sha256_str(clip_res["exportHtml"]),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        # -------------------------------------------------------------------
        # Check 2 (Fix 2): Studio CSP + Blob Worker + http: bitmap rejection
        #                  in both HTML and JSON with ZERO network requests
        # -------------------------------------------------------------------
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False
        })
        driver.execute_cdp_cmd("Network.enable", {})
        driver.get(studio_url)
        time.sleep(0.35)

        # Verify Blob Web Worker still runs on file:// under studio CSP, and CSP blocks fetch()
        studio_sec = driver.execute_async_script("""
          const done = arguments[0];
          const workerEnabled = window.SpeedsterApp.isWorkerCommitEnabled();
          let cspConnectViolated = false;
          document.addEventListener('securitypolicyviolation', (ev) => {
            if (ev.violatedDirective && ev.violatedDirective.indexOf('connect-src') >= 0) {
              cspConnectViolated = true;
            }
          });
          fetch('https://tracker.invalid/ping').then(
            () => done({ workerEnabled, fetchBlocked: false, cspConnectViolated }),
            (err) => setTimeout(() => done({ workerEnabled, fetchBlocked: true, cspConnectViolated, err: String(err) }), 100)
          );
        """)
        assert studio_sec["workerEnabled"] is True, f"Studio Blob Web Worker failed under CSP on file://: {studio_sec}"
        assert studio_sec["fetchBlocked"] is True and studio_sec["cspConnectViolated"] is True, (
            f"Studio CSP did not block fetch(): {studio_sec}"
        )

        # Build an HTML file and a JSON file with an http:// picture URL
        bad_files = driver.execute_script("""
          const C = window.SpeedsterCore;
          const badDoc = C.createDocument({ fps: 24 });
          C.addLibraryBitmap(badDoc, 'tracker.png', 16, 16, 'http://tracker.invalid/seen.png');
          const jsonText = JSON.stringify(badDoc);
          const htmlText = '<!doctype html><html><body><script id="speedster-data" type="application/json">' +
            JSON.stringify({ format: 'speedster-player-v1', title: 'Bad', author: '', loop: false, doc: badDoc }) +
            '</' + 'script></body></html>';
          return { jsonText, htmlText };
        """)

        bad_json_path = tmp_dir / "bad-http-bitmap.json"
        bad_html_path = tmp_dir / "bad-http-bitmap.html"
        bad_json_path.write_text(bad_files["jsonText"], encoding="utf-8")
        bad_html_path.write_text(bad_files["htmlText"], encoding="utf-8")

        # Flush performance log before uploading
        driver.get_log("performance")

        # Upload bad JSON via real #file-open-json input
        driver.find_element(By.CSS_SELECTOR, 'input[type="file"][accept=".json,.html,.htm"]').send_keys(str(bad_json_path))
        time.sleep(0.35)
        json_status = driver.find_element(By.ID, "status-msg").text

        # Upload bad HTML via real #file-open-json input
        driver.find_element(By.CSS_SELECTOR, 'input[type="file"][accept=".json,.html,.htm"]').send_keys(str(bad_html_path))
        time.sleep(0.35)
        html_status = driver.find_element(By.ID, "status-msg").text

        # Inspect CDP Network.requestWillBeSent logs for any http/https requests
        perf_logs = driver.get_log("performance")
        http_requests = []
        for entry in perf_logs:
            msg = json.loads(entry["message"])["message"]
            if msg.get("method") == "Network.requestWillBeSent":
                req_url = msg.get("params", {}).get("request", {}).get("url", "")
                if req_url.startswith("http://") or req_url.startswith("https://"):
                    http_requests.append(req_url)

        assert len(http_requests) == 0, f"Opening bad bitmap file caused HTTP requests: {http_requests}"
        assert "data:image/" in json_status and "Load failed" in json_status, (
            f"Expected plain error for bad JSON bitmap, got: {json_status!r}"
        )
        assert "data:image/" in html_status and "Load failed" in html_status, (
            f"Expected plain error for bad HTML bitmap, got: {html_status!r}"
        )

        summary["checks"]["studioCspAndHttpBitmapRejection"] = {
            "workerEnabledOnFileUrl": True,
            "cspBlockedFetch": True,
            "httpRequestsObserved": 0,
            "jsonErrorShown": json_status,
            "htmlErrorShown": html_status,
        }
        jsonl_records.append({
            "suite": "18-r31-fixes-browser",
            "metric": "studio_csp_and_http_bitmap_rejection",
            "workerEnabled": True,
            "httpRequestsObserved": 0,
            "codeSha256": code_sha,
            "inputSha256": sha256_str(bad_files["htmlText"]),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        # -------------------------------------------------------------------
        # Check 3 (Fix 4): Failed export disables Save & Send and never saves
        # -------------------------------------------------------------------
        driver.get(studio_url)
        time.sleep(0.3)
        fail_exp = driver.execute_script("""
          const st = window.SpeedsterApp.getState();
          // Mock canShare so both Save and Send buttons render
          Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true });

          // Spy on <a download> clicks
          let downloadClicks = 0;
          const origClick = HTMLAnchorElement.prototype.click;
          HTMLAnchorElement.prototype.click = function() {
            if (this.hasAttribute('download')) downloadClicks++;
            return origClick.apply(this, arguments);
          };

          const origW = st.doc.stageWidth;
          st.doc.stageWidth = 1000.5; // invalid non-integer twips -> export fails!
          document.getElementById('share-btn').click();

          const sizeTextErr = document.getElementById('share-size-val').textContent;
          const saveDisabledErr = document.getElementById('share-save-btn').disabled;
          const sendDisabledErr = document.getElementById('share-send-btn').disabled;

          // Attempt clicking Save (both natively while disabled, and forcing click handler if enabled)
          document.getElementById('share-save-btn').click();
          const downloadsAfterErrClick = downloadClicks;

          // Fix stageWidth and trigger input event -> buttons must re-enable!
          st.doc.stageWidth = origW;
          const titleInp = document.getElementById('share-title');
          titleInp.value = 'Recovered';
          titleInp.dispatchEvent(new Event('input', { bubbles: true }));

          const sizeTextOk = document.getElementById('share-size-val').textContent;
          const saveDisabledOk = document.getElementById('share-save-btn').disabled;
          const sendDisabledOk = document.getElementById('share-send-btn').disabled;

          document.getElementById('share-close-btn').click();
          HTMLAnchorElement.prototype.click = origClick;

          return {
            sizeTextErr, saveDisabledErr, sendDisabledErr, downloadsAfterErrClick,
            sizeTextOk, saveDisabledOk, sendDisabledOk
          };
        """)

        assert fail_exp["sizeTextErr"].startswith("Error:"), f"Expected Error: in share modal, got {fail_exp}"
        assert fail_exp["saveDisabledErr"] is True, f"Save button was NOT disabled on failed export: {fail_exp}"
        assert fail_exp["sendDisabledErr"] is True, f"Send button was NOT disabled on failed export: {fail_exp}"
        assert fail_exp["downloadsAfterErrClick"] == 0, f"Download occurred on failed export: {fail_exp}"
        assert fail_exp["saveDisabledOk"] is False and fail_exp["sendDisabledOk"] is False, (
            f"Buttons did not re-enable after fixing doc: {fail_exp}"
        )

        summary["checks"]["failedExportDisablesButtons"] = fail_exp
        jsonl_records.append({
            "suite": "18-r31-fixes-browser",
            "metric": "failed_export_disables_save_and_send",
            "saveDisabledOnError": True,
            "sendDisabledOnError": True,
            "downloadsOnError": 0,
            "codeSha256": code_sha,
            "inputSha256": sha256_str("stageWidth=1000.5"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        # -------------------------------------------------------------------
        # Check 4 (Fix 5): Space on focused #ctrl-mute toggles mute, not pause
        # -------------------------------------------------------------------
        # Reuse clip_html_path (24 frames -> 1.0s; enable loop or test fast? Let's export a 120-frame loopable doc!)
        loop_html = driver.execute_script("""
          const C = window.SpeedsterCore;
          const d = C.createDocument({ fps: 24 });
          d.mainTimeline.totalFrames = 120;
          window.SpeedsterApp.loadDoc(d);
          return window.SpeedsterApp.buildExportHtml({ title: 'Space Key Test', author: 'Test', loop: true });
        """)
        space_html_path = tmp_dir / "space-key.html"
        space_html_path.write_text(loop_html, encoding="utf-8")

        driver.get(space_html_path.resolve().as_uri())
        ready2 = driver.execute_async_script("""
          const done = arguments[0];
          (function poll() {
            if (window.SpeedsterPlayer && window.SpeedsterPlayer.isReady()) done(true);
            else setTimeout(poll, 20);
          })();
        """)
        assert ready2 is True

        # Start playing via real click
        driver.find_element(By.ID, "play-overlay-btn").click()
        time.sleep(0.15)
        st_start = driver.execute_script("const s = window.SpeedsterPlayer.getState(); return { playing: s.playing, muted: s.muted };")
        assert st_start["playing"] is True and st_start["muted"] is False, f"Unexpected start state: {st_start}"

        # Focus #ctrl-mute and press real Space
        mute_btn = driver.find_element(By.ID, "ctrl-mute")
        driver.execute_script("arguments[0].focus();", mute_btn)
        mute_btn.send_keys(Keys.SPACE)
        time.sleep(0.12)
        st_after_mute_space = driver.execute_script("const s = window.SpeedsterPlayer.getState(); return { playing: s.playing, muted: s.muted };")
        assert st_after_mute_space["muted"] is True, f"Space on focused #ctrl-mute did not toggle mute: {st_after_mute_space}"
        assert st_after_mute_space["playing"] is True, f"Space on focused #ctrl-mute wrongly paused playback: {st_after_mute_space}"

        # Blur #ctrl-mute (focus body) and press real Space -> must pause!
        driver.execute_script("document.activeElement.blur(); document.body.focus();")
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.SPACE)
        time.sleep(0.12)
        st_after_body_space = driver.execute_script("const s = window.SpeedsterPlayer.getState(); return { playing: s.playing, muted: s.muted };")
        assert st_after_body_space["playing"] is False, f"Space on body did not pause playback: {st_after_body_space}"

        summary["checks"]["spaceOnFocusedButton"] = {
            "afterMuteSpace": st_after_mute_space,
            "afterBodySpace": st_after_body_space,
        }
        jsonl_records.append({
            "suite": "18-r31-fixes-browser",
            "metric": "player_space_on_focused_button",
            "muteToggledWithoutPause": True,
            "bodySpacePaused": True,
            "codeSha256": code_sha,
            "inputSha256": sha256_str(loop_html),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        summary["passed"] = True
        append_jsonl(jsonl_records)
        (RESULTS_DIR / "18-r31-fixes-browser.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(
            "PASS 18-r31-fixes-browser ("
            "clip real stage vs player parity=24/24 frames 0 mismatches, "
            "studio CSP+Worker OK + 0 HTTP requests on bad HTML/JSON bitmaps, "
            "failed export disables Save+Send, "
            "Space on focused #ctrl-mute toggles mute without pausing)"
        )
    finally:
        driver.quit()
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
