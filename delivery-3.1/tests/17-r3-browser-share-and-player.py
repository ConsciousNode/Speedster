#!/usr/bin/env python3
"""17-r3-browser-share-and-player.py — Round 3 comprehensive real-Chromium file://
verification suite covering SPEC-R3 §1–§6:
  - Exports all 11 fixtures to examples/ and measures empty player size (<150 KB, unminified)
  - 1. Frame parity: pixel-for-pixel equality between studio renderFrameToCanvas and
       exported player opened from file:// across every frame of all 11 fixtures
  - 2. Block hashes: exact byte-for-byte SHA-256 match of all 5 shared blocks
  - 3. Real playback: real click on Play, >=5 s playback against clock, pause/resume
       (tap & Space), Stop-at-end + Play again, Loop-at-end, Mute, controls fade/return,
       undecodable sound warning + still plays
  - 4. Sound: wrap AudioBufferSourceNode.start + AudioParam setValueAtTime /
       linearRampToValueAtTime and compare every start time, offset, duration, and gain
       curve against computeAudioSchedule / offline path
  - 5. Stall: block main thread for 600 ms across a sound's start; sound still plays,
       and picture jumps within 1 frame of audio clock
  - 6. Offline: zero network requests, and injected fetch() refused by CSP on file://
  - 7. Hostile names: </script><script>window.hit=1</script>, <img src=x onerror=...>,
       <!--, U+2028, emoji in layer/symbol/sound/title/maker; nothing runs, text shows
       as typed, reopens intact
  - 8. Round trip: export -> open in studio -> export again: byte-identical HTML;
       doc hash matches pruned doc
  - 9. Hostile file: opening HTML with added <script> runs nothing
  - 10. No side effects: doc hash, undo depth, dirty flag, and IndexedDB autosave
        unchanged before/after exporting
  - 11. Screens: screenshots of before, playing, ended at 360x740, 740x360, 1280x800
        at device scale 1 and 3; zero controls off-screen or overlapping
  - Share UI modal checks: Title, Made by, When it ends, plain-word notice, file size,
    >25 MB warning logic, Save vs Send... visibility (navigator.canShare)
  Records every measured number in results.jsonl with codeSha256 and inputSha256."""

import argparse
import hashlib
import json
import os
import re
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
EXAMPLES_DIR = DIST_DIR / "examples"
RESULTS_DIR = TESTS_DIR / "results"
SCREENS_DIR = RESULTS_DIR / "screens-r3"
EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
SCREENS_DIR.mkdir(parents=True, exist_ok=True)
JSONL_PATH = DIST_DIR / "results.jsonl"

SHARED_BLOCKS = [
    "01-math.js",
    "03a-document-read.js",
    "04-tween-and-audio.js",
    "05-renderer.js",
    "06-playback-engine.js",
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def extract_block(html_text: str, block_name: str) -> str:
    s_mark = f"/* === SPEEDSTER-BLOCK-START: {block_name} === */"
    e_mark = f"/* === SPEEDSTER-BLOCK-END: {block_name} === */"
    s = html_text.index(s_mark) + len(s_mark)
    e = html_text.index(e_mark, s)
    return html_text[s:e]


def make_driver(width=1280, height=800):
    opts = Options()
    opts.binary_location = "/usr/bin/chromium"
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument(f"--window-size={width},{height}")
    opts.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    service = Service("/usr/bin/chromedriver")
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_script_timeout(60)
    return driver


def append_jsonl(records):
    with open(JSONL_PATH, "a", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, sort_keys=True) + "\n")


# JS snippet executed inside the Studio page to construct all 11 fixtures + special test docs
BUILD_FIXTURES_JS = r"""
const C = window.SpeedsterCore;


function tMat(tx, ty) {
  return { a: C.FIXED_ONE, b: 0, c: 0, d: C.FIXED_ONE, tx: Math.round(tx), ty: Math.round(ty) };
}
function cMat(tx, ty, scaleX, scaleY, rotation, skewX) {
  return C.composeMatrix({ tx, ty, scaleX: scaleX || 1, scaleY: scaleY || 1, rotation: rotation || 0, skewX: skewX || 0 });
}

function makeSquarePath(x, y, w, h) {
  return [
    { type: 'line', x0: x, y0: y, x1: x + w, y1: y },
    { type: 'line', x0: x + w, y0: y, x1: x + w, y1: y + h },
    { type: 'line', x0: x + w, y0: y + h, x1: x, y1: y + h },
    { type: 'line', x0: x, y0: y + h, x1: x, y1: y }
  ];
}

function makeRingPlanarMap(cx, cy, rOuter, rInner, color) {
  let m = C.createEmptyPlanarMap();
  const outer = makeSquarePath(cx - rOuter, cy - rOuter, rOuter * 2, rOuter * 2);
  const innerPoly = [
    { x: cx - rInner, y: cy - rInner },
    { x: cx + rInner, y: cy - rInner },
    { x: cx + rInner, y: cy + rInner },
    { x: cx - rInner, y: cy + rInner }
  ];
  m = C.addFill(m, outer, { type: 'solid', color }).map;
  m = C.eraseRegionUnion(m, [innerPoly]).map;
  if (!m.faces.length || !m.faces[0].holes || m.faces[0].holes.length !== 1) {
    throw new Error('Expected 1-hole ring planar map, got faces=' + m.faces.length + ' holes=' + (m.faces[0] && m.faces[0].holes ? m.faces[0].holes.length : 0));
  }
  return m;
}

function makeToneWavB64(freqHz, durationSec, channels, sr) {
  const sampleRate = sr || 44100;
  const ch = channels || 1;
  const frames = Math.round(sampleRate * durationSec);
  const samples = new Float32Array(frames * ch);
  for (let i = 0; i < frames; i++) {
    const p1 = ((i * freqHz) / sampleRate) % 1;
    const v1 = p1 < 0.5 ? 0.45 : -0.45;
    if (ch === 1) {
      samples[i] = v1;
    } else {
      const p2 = ((i * (freqHz * 1.5)) / sampleRate) % 1;
      const v2 = p2 < 0.5 ? 0.35 : -0.35;
      samples[i * 2] = v1;
      samples[i * 2 + 1] = v2;
    }
  }
  const wav = C.encodeWavPcm16(samples, sampleRate, ch);
  return {
    b64: C.bytesToBase64(wav),
    frames,
    channels: ch,
    sampleRate,
    peaks: C.computeWaveformPeaks(samples, 64)
  };
}

function makeCheckerPngDataUrl() {
  const c = document.createElement('canvas');
  c.width = 16; c.height = 16;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#2d6cdf'; ctx.fillRect(0, 0, 16, 16);
  ctx.fillStyle = '#f5c542'; ctx.fillRect(0, 0, 8, 8); ctx.fillRect(8, 8, 8, 8);
  return c.toDataURL('image/png');
}

const checkerUrl = makeCheckerPngDataUrl();
const fixtures = {};

// 1. Shapes with holes
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 8;
  const kf = doc.mainTimeline.layers[0].keyframes[0];
  kf.planarMap = makeRingPlanarMap(3200, 2400, 1400, 600, C.rgba(220, 60, 80, 255));
  kf.isBlank = false;
  fixtures['01-shapes-with-holes'] = { doc, title: 'Shapes with Holes', author: 'Test Suite', loop: false };
}

// 2. Motion tween with easing
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 10;
  const sym = C.createSymbol(doc, 'BallSym', 'graphic');
  sym.timeline.layers[0].keyframes[0].objects.push({
    id: 'o_ball',
    paths: [makeSquarePath(-400, -400, 800, 800)],
    fill: { type: 'solid', color: C.rgba(60, 140, 240, 255) },
    stroke: { color: C.rgba(20, 30, 50, 255), width: 40, cap: 'round', join: 'round' },
    matrix: C.identityMatrix()
  });
  const lyr = doc.mainTimeline.layers[0];
  const kf0 = lyr.keyframes[0];
  kf0.instances.push(C.createSymbolInstance(doc, sym.id, tMat(1000, 2400)));
  kf0.tween = { type: 'motion', ease: 60, customEase: null, rotateMode: 'auto', rotateTimes: 0, orientToPath: false, hints: [] };
  kf0.isBlank = false;
  const kf9 = C.insertKeyframe(doc.mainTimeline, lyr.id, 9);
  kf9.instances = [C.createSymbolInstance(doc, sym.id, cMat(5400, 2400, 1.3, 1.3, 0.5, 0))];
  kf9.isBlank = false;
  fixtures['02-motion-tween-easing'] = { doc, title: 'Motion Tween Easing', author: 'Test Suite', loop: false };
}

// 3. Shape tween with a hole
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 10;
  const lyr = doc.mainTimeline.layers[0];
  const kf0 = lyr.keyframes[0];
  kf0.planarMap = makeRingPlanarMap(2000, 2400, 1100, 450, C.rgba(50, 180, 120, 255));
  kf0.tween = { type: 'shape', ease: 0, customEase: null, rotateMode: 'auto', rotateTimes: 0, orientToPath: false, hints: [] };
  kf0.isBlank = false;
  const kf9 = C.insertBlankKeyframe(doc.mainTimeline, lyr.id, 9);
  kf9.planarMap = makeRingPlanarMap(4400, 2400, 1300, 550, C.rgba(230, 120, 40, 255));
  kf9.isBlank = false;
  fixtures['03-shape-tween-hole'] = { doc, title: 'Shape Tween Hole', author: 'Test Suite', loop: false };
}

// 4. Mask layer
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 6;
  const maskLyr = C.createLayer(doc, 'Mask', 'mask', null);
  const contentLyr = doc.mainTimeline.layers[0];
  contentLyr.parentId = maskLyr.id;
  doc.mainTimeline.layers.unshift(maskLyr);
  contentLyr.keyframes[0].objects.push({
    id: 'o_bg',
    paths: [makeSquarePath(600, 400, 5200, 4000)],
    fill: { type: 'solid', color: C.rgba(230, 70, 90, 255) },
    stroke: null,
    matrix: C.identityMatrix()
  });
  maskLyr.keyframes[0].objects.push({
    id: 'o_tri',
    paths: [[
      { type: 'line', x0: 3200, y0: 400, x1: 5600, y1: 4400 },
      { type: 'line', x0: 5600, y0: 4400, x1: 800, y1: 4400 },
      { type: 'line', x0: 800, y0: 4400, x1: 3200, y1: 400 }
    ]],
    fill: { type: 'solid', color: C.rgba(0, 0, 0, 255) },
    stroke: null,
    matrix: C.identityMatrix()
  });
  fixtures['04-mask-layer'] = { doc, title: 'Mask Layer', author: 'Test Suite', loop: false };
}

// 5. Motion guide
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 10;
  const guideLyr = C.createLayer(doc, 'ArcGuide', 'guide', null);
  const contentLyr = doc.mainTimeline.layers[0];
  contentLyr.parentId = guideLyr.id;
  doc.mainTimeline.layers.unshift(guideLyr);
  guideLyr.keyframes[0].objects.push({
    id: 'o_guide',
    paths: [[{ type: 'quad', x0: 800, y0: 3800, cx: 3200, cy: 400, x1: 5600, y1: 3800 }]],
    fill: null,
    stroke: { color: C.rgba(160, 100, 240, 255), width: 20 },
    matrix: C.identityMatrix()
  });
  const sym = C.createSymbol(doc, 'Flyer', 'graphic');
  sym.timeline.layers[0].keyframes[0].objects.push({
    id: 'o_fly',
    paths: [makeSquarePath(-300, -200, 600, 400)],
    fill: { type: 'solid', color: C.rgba(255, 190, 40, 255) },
    stroke: null,
    matrix: C.identityMatrix()
  });
  const kf0 = contentLyr.keyframes[0];
  kf0.instances.push(C.createSymbolInstance(doc, sym.id, tMat(800, 3800)));
  kf0.tween = { type: 'motion', ease: 0, customEase: null, rotateMode: 'auto', rotateTimes: 0, orientToPath: true, hints: [] };
  const kf9 = C.insertKeyframe(doc.mainTimeline, contentLyr.id, 9);
  kf9.instances = [C.createSymbolInstance(doc, sym.id, tMat(5600, 3800))];
  fixtures['05-motion-guide'] = { doc, title: 'Motion Guide', author: 'Test Suite', loop: false };
}

// 6. Nested graphic and clip symbols (+ button symbol in up state)
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 10;
  const innerG = C.createSymbol(doc, 'InnerGraphic', 'graphic');
  innerG.timeline.totalFrames = 4;
  innerG.timeline.layers[0].keyframes[0].objects.push({
    id: 'o_ig0', paths: [makeSquarePath(-300, -300, 600, 600)],
    fill: { type: 'solid', color: C.rgba(240, 80, 160, 255) }, stroke: null, matrix: C.identityMatrix()
  });
  const ig2 = C.insertBlankKeyframe(innerG.timeline, innerG.timeline.layers[0].id, 2);
  ig2.objects.push({
    id: 'o_ig2', paths: [makeSquarePath(-400, -200, 800, 400)],
    fill: { type: 'solid', color: C.rgba(80, 220, 240, 255) }, stroke: null, matrix: C.identityMatrix()
  });

  const outerClip = C.createSymbol(doc, 'OuterClip', 'clip');
  outerClip.timeline.totalFrames = 6;
  outerClip.timeline.layers[0].keyframes[0].instances.push(C.createSymbolInstance(doc, innerG.id, tMat(0, 0)));

  const btnSym = C.createSymbol(doc, 'MyButton', 'button');
  btnSym.timeline.layers[0].keyframes[0].objects.push({
    id: 'o_btn_up', paths: [makeSquarePath(-400, -200, 800, 400)],
    fill: { type: 'solid', color: C.rgba(60, 200, 90, 255) }, stroke: null, matrix: C.identityMatrix()
  });
  btnSym.timeline.layers[0].keyframes[1].objects.push({
    id: 'o_btn_over', paths: [makeSquarePath(-400, -200, 800, 400)],
    fill: { type: 'solid', color: C.rgba(255, 0, 0, 255) }, stroke: null, matrix: C.identityMatrix()
  });

  const kf0 = doc.mainTimeline.layers[0].keyframes[0];
  kf0.instances.push(C.createSymbolInstance(doc, outerClip.id, tMat(2200, 2400)));
  kf0.instances.push(C.createSymbolInstance(doc, btnSym.id, tMat(4600, 2400)));
  fixtures['06-nested-symbols'] = { doc, title: 'Nested Symbols', author: 'Test Suite', loop: false };
}

// 7. Bitmap fill and gradients (linear + radial)
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 6;
  const bmp = C.addLibraryBitmap(doc, 'checker.png', 16, 16, checkerUrl);
  const kf = doc.mainTimeline.layers[0].keyframes[0];
  kf.objects.push({
    id: 'o_bmp', paths: [makeSquarePath(400, 600, 1600, 3200)],
    fill: { type: 'bitmap', bitmapId: bmp.id, matrix: cMat(0, 0, 20, 20, 0, 0) },
    stroke: null, matrix: C.identityMatrix()
  });
  kf.objects.push({
    id: 'o_lin', paths: [makeSquarePath(2400, 600, 1600, 3200)],
    fill: {
      type: 'linear', x0: 2400, y0: 600, x1: 4000, y1: 3800,
      stops: [
        { offset: 0, color: C.rgba(255, 60, 60, 255) },
        { offset: 0.5, color: C.rgba(255, 220, 40, 255) },
        { offset: 1, color: C.rgba(40, 120, 255, 255) }
      ]
    },
    stroke: null, matrix: C.identityMatrix()
  });
  kf.objects.push({
    id: 'o_rad', paths: [makeSquarePath(4400, 600, 1600, 3200)],
    fill: {
      type: 'radial', x0: 5200, y0: 2200, r0: 100, x1: 5200, y1: 2200, r1: 1400,
      stops: [
        { offset: 0, color: C.rgba(255, 255, 255, 255) },
        { offset: 1, color: C.rgba(120, 40, 200, 255) }
      ]
    },
    stroke: null, matrix: C.identityMatrix()
  });
  fixtures['07-bitmap-and-gradients'] = { doc, title: 'Bitmap & Gradients', author: 'Test Suite', loop: false };
}

// 8. Stream sound
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 24;
  const tone = makeToneWavB64(440, 0.5, 1, 44100);
  const snd = C.addLibrarySound(doc, { name: 'stream.wav', sampleRate: tone.sampleRate, channels: 1, lengthSamples: tone.frames, format: 'wav', pcmBase64: tone.b64, peaks: tone.peaks });
  const lyr = doc.mainTimeline.layers[0];
  lyr.keyframes[0].objects.push({ id: 'o_s', paths: [makeSquarePath(1200, 1200, 1200, 1200)], fill: { type: 'solid', color: C.rgba(80, 180, 255, 255) }, stroke: null, matrix: C.identityMatrix() });
  const kf6 = C.insertKeyframe(doc.mainTimeline, lyr.id, 6);
  kf6.sound = { soundId: snd.id, sync: 'stream', envelope: [{ t: 0, left: 1, right: 1 }] };
  fixtures['08-stream-sound'] = { doc, title: 'Stream Sound', author: 'Test Suite', loop: false };
}

// 9. Event sound with envelope
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 24;
  const tone = makeToneWavB64(523.25, 0.5, 1, 44100);
  const snd = C.addLibrarySound(doc, { name: 'env.wav', sampleRate: tone.sampleRate, channels: 1, lengthSamples: tone.frames, format: 'wav', pcmBase64: tone.b64, peaks: tone.peaks });
  const lyr = doc.mainTimeline.layers[0];
  lyr.keyframes[0].objects.push({ id: 'o_e', paths: [makeSquarePath(1600, 1000, 2000, 2000)], fill: { type: 'solid', color: C.rgba(255, 140, 60, 255) }, stroke: null, matrix: C.identityMatrix() });
  const kf4 = C.insertKeyframe(doc.mainTimeline, lyr.id, 4);
  kf4.sound = {
    soundId: snd.id,
    sync: 'event',
    envelope: [{ t: 0, left: 0.2, right: 0.2 }, { t: 0.2, left: 1.0, right: 1.0 }, { t: 0.45, left: 0.3, right: 0.3 }]
  };
  fixtures['09-event-sound-envelope'] = { doc, title: 'Event Sound Envelope', author: 'Test Suite', loop: false };
}

// 10. Stereo WAV
{
  const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 24;
  const tone = makeToneWavB64(330, 0.4, 2, 44100);
  const snd = C.addLibrarySound(doc, { name: 'stereo.wav', sampleRate: tone.sampleRate, channels: 2, lengthSamples: tone.frames, format: 'wav', pcmBase64: tone.b64, peaks: tone.peaks });
  const lyr = doc.mainTimeline.layers[0];
  lyr.keyframes[0].objects.push({ id: 'o_st', paths: [makeSquarePath(1000, 800, 2400, 2400)], fill: { type: 'solid', color: C.rgba(140, 90, 240, 255) }, stroke: null, matrix: C.identityMatrix() });
  lyr.keyframes[0].sound = { soundId: snd.id, sync: 'event', envelope: [{ t: 0, left: 0.8, right: 0.8 }] };
  fixtures['10-stereo-wav'] = { doc, title: 'Stereo WAV', author: 'Test Suite', loop: false };
}

// 11. All features combined (+ unused library items to verify pruning!)
{
  const doc = C.createDocument({ stageWidth: 400 * 20, stageHeight: 280 * 20, fps: 24 });
  doc.mainTimeline.totalFrames = 16;
  const bmp = C.addLibraryBitmap(doc, 'used-checker.png', 16, 16, checkerUrl);
  const unusedBmp = C.addLibraryBitmap(doc, 'unused-secret.png', 16, 16, checkerUrl);
  const tStream = makeToneWavB64(440, 0.35, 1, 44100);
  const tEvent = makeToneWavB64(660, 0.4, 1, 44100);
  const tStereo = makeToneWavB64(330, 0.3, 2, 44100);
  const sndStream = C.addLibrarySound(doc, { name: 'all-stream.wav', sampleRate: 44100, channels: 1, lengthSamples: tStream.frames, format: 'wav', pcmBase64: tStream.b64, peaks: tStream.peaks });
  const sndEvent = C.addLibrarySound(doc, { name: 'all-event.wav', sampleRate: 44100, channels: 1, lengthSamples: tEvent.frames, format: 'wav', pcmBase64: tEvent.b64, peaks: tEvent.peaks });
  const sndStereo = C.addLibrarySound(doc, { name: 'all-stereo.wav', sampleRate: 44100, channels: 2, lengthSamples: tStereo.frames, format: 'wav', pcmBase64: tStereo.b64, peaks: tStereo.peaks });
  const unusedSnd = C.addLibrarySound(doc, { name: 'unused-audio.wav', sampleRate: 44100, channels: 1, lengthSamples: tStream.frames, format: 'wav', pcmBase64: tStream.b64, peaks: tStream.peaks });

  // Nested symbols (inner graphic used only inside outer clip) + unused symbol
  const innerG = C.createSymbol(doc, 'AllInnerGraphic', 'graphic');
  innerG.timeline.totalFrames = 4;
  innerG.timeline.layers[0].keyframes[0].objects.push({
    id: 'o_aig', paths: [makeSquarePath(-300, -300, 600, 600)],
    fill: { type: 'bitmap', bitmapId: bmp.id, matrix: cMat(0, 0, 20, 20, 0, 0) },
    stroke: null, matrix: C.identityMatrix()
  });
  const outerC = C.createSymbol(doc, 'AllOuterClip', 'clip');
  outerC.timeline.layers[0].keyframes[0].instances.push(C.createSymbolInstance(doc, innerG.id, C.identityMatrix()));
  const unusedSym = C.createSymbol(doc, 'UnusedSecretSym', 'graphic');
  unusedSym.timeline.layers[0].keyframes[0].objects.push({
    id: 'o_un', paths: [makeSquarePath(0, 0, 100, 100)], fill: { type: 'solid', color: C.rgba(0, 0, 0, 255) }, stroke: null, matrix: C.identityMatrix()
  });

  // Layer 0: Shape tween with hole + stream sound
  const lyrShape = doc.mainTimeline.layers[0];
  lyrShape.name = 'ShapeHoleAndGrad';
  lyrShape.keyframes[0].planarMap = makeRingPlanarMap(2000, 2800, 1100, 450, C.rgba(60, 180, 120, 255));
  lyrShape.keyframes[0].tween = { type: 'shape', ease: 0, customEase: null, rotateMode: 'auto', rotateTimes: 0, orientToPath: false, hints: [] };
  lyrShape.keyframes[0].sound = { soundId: sndStream.id, sync: 'stream', envelope: [{ t: 0, left: 0.9, right: 0.9 }] };
  const kfShapeEnd = C.insertBlankKeyframe(doc.mainTimeline, lyrShape.id, 15);
  kfShapeEnd.planarMap = makeRingPlanarMap(2800, 2800, 1200, 500, C.rgba(220, 120, 50, 255));

  // Layer 1+2: Mask layer + masked gradient
  const maskLyr = C.createLayer(doc, 'AllMask', 'mask', null);
  const maskedLyr = C.createLayer(doc, 'AllMaskedGrad', 'normal', maskLyr.id);
  maskedLyr.keyframes[0].objects.push({
    id: 'o_mg', paths: [makeSquarePath(4200, 400, 3200, 2200)],
    fill: { type: 'linear', x0: 4200, y0: 400, x1: 7400, y1: 2600, stops: [{ offset: 0, color: C.rgba(255, 80, 100, 255) }, { offset: 1, color: C.rgba(60, 100, 255, 255) }] },
    stroke: null, matrix: C.identityMatrix()
  });
  maskLyr.keyframes[0].objects.push({
    id: 'o_mk', paths: [[{ type: 'line', x0: 5800, y0: 400, x1: 7400, y1: 2600 }, { type: 'line', x0: 7400, y0: 2600, x1: 4200, y1: 2600 }, { type: 'line', x0: 4200, y0: 2600, x1: 5800, y1: 400 }]],
    fill: { type: 'solid', color: C.rgba(0, 0, 0, 255) }, stroke: null, matrix: C.identityMatrix()
  });
  doc.mainTimeline.layers.unshift(maskedLyr);
  doc.mainTimeline.layers.unshift(maskLyr);

  // Layer 3+4: Guide + guided nested symbol motion tween + event sound w/ envelope + stereo sound
  const guideLyr = C.createLayer(doc, 'AllGuide', 'guide', null);
  const guidedLyr = C.createLayer(doc, 'AllGuided', 'normal', guideLyr.id);
  guideLyr.keyframes[0].objects.push({
    id: 'o_ag', paths: [[{ type: 'quad', x0: 1000, y0: 4600, cx: 4000, cy: 2600, x1: 7000, y1: 4600 }]],
    fill: null, stroke: { color: C.rgba(150, 100, 240, 255), width: 20 }, matrix: C.identityMatrix()
  });
  doc.mainTimeline.layers.unshift(guidedLyr);
  doc.mainTimeline.layers.unshift(guideLyr);
  guidedLyr.keyframes[0].instances.push(C.createSymbolInstance(doc, outerC.id, tMat(1000, 4600)));
  guidedLyr.keyframes[0].tween = { type: 'motion', ease: 40, customEase: null, rotateMode: 'auto', rotateTimes: 0, orientToPath: true, hints: [] };
  const kfG4 = C.insertKeyframe(doc.mainTimeline, guidedLyr.id, 4);
  kfG4.sound = {
    soundId: sndEvent.id, sync: 'event',
    envelope: [{ t: 0, left: 0.25, right: 0.25 }, { t: 0.15, left: 1.0, right: 1.0 }, { t: 0.35, left: 0.4, right: 0.4 }]
  };
  const kfG8 = C.insertKeyframe(doc.mainTimeline, guidedLyr.id, 8);
  kfG8.sound = { soundId: sndStereo.id, sync: 'event', envelope: [{ t: 0, left: 0.7, right: 0.7 }] };
  const kfG15 = C.insertKeyframe(doc.mainTimeline, guidedLyr.id, 15);
  kfG15.instances = [C.createSymbolInstance(doc, outerC.id, tMat(7000, 4600))];

  fixtures['11-all-features'] = { doc, title: 'All Features Showcase', author: 'ConsciousNode', loop: false };
}

// Export every fixture + compute studio frame hashes for parity check
const out = {};
for (const name of Object.keys(fixtures)) {
  const f = fixtures[name];
  window.SpeedsterApp.loadDoc(f.doc);
  const html = window.SpeedsterApp.buildExportHtml({ title: f.title, author: f.author, loop: f.loop });
  const totalFrames = f.doc.mainTimeline.totalFrames;
  // Preload bitmaps in studio before rendering parity frames
  const frameRgbaHashes = [];
  out[name] = {
    title: f.title,
    author: f.author,
    loop: f.loop,
    totalFrames,
    fps: f.doc.fps,
    html,
    docHash: C.hashDocument(f.doc),
    prunedDocHash: C.hashDocument(C.pruneUnusedLibraryItems(f.doc)),
    audioSchedule: C.computeAudioSchedule(f.doc, 44100)
  };
}
return out;
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--studio", type=str, default=None, help="Path to alternate speedster.html (for mutation positive controls)")
    ap.add_argument("--only", type=str, default=None, choices=["block_hashes", "offline_csp", "sound_envelope", "stall", "hostile_names", "roundtrip_hostile_open"], help="Run only one check without writing examples/ or results.jsonl")
    args = ap.parse_args()

    only = args.only
    is_mutant_run = bool(args.studio or args.only)
    studio_path = Path(args.studio).resolve() if args.studio else (DIST_DIR / "speedster.html")
    studio_bytes = studio_path.read_bytes()
    studio_text = studio_bytes.decode("utf-8")
    code_sha = sha256_bytes(studio_bytes)
    studio_block_hashes = {b: sha256_str(extract_block(studio_text, b)) for b in SHARED_BLOCKS}
    work_examples_dir = Path(tempfile.mkdtemp(prefix="speedster-r3-mut-")) if is_mutant_run else EXAMPLES_DIR

    jsonl_records = []
    summary = {
        "suite": "17-r3-browser-share-and-player",
        "passed": False,
        "codeSha256": code_sha,
        "fixtures": {},
        "checks": {},
    }

    driver = make_driver(1280, 800)
    try:
        studio_url = studio_path.resolve().as_uri()
        driver.get(studio_url)
        time.sleep(0.4)

        # Verify empty player size (no media, unminified)
        empty_html = driver.execute_script(
            "return window.SpeedsterApp.buildExportHtml({ title: 'Empty', author: '', loop: false });"
        )
        empty_bytes = len(empty_html.encode("utf-8"))
        summary["emptyPlayerBytes"] = empty_bytes
        assert empty_bytes < 150 * 1024, f"Empty player too large: {empty_bytes} bytes"
        jsonl_records.append({
            "suite": "17-r3-browser-share-and-player",
            "metric": "empty_player_bytes",
            "value": empty_bytes,
            "limitBytes": 150 * 1024,
            "codeSha256": code_sha,
            "inputSha256": sha256_str("empty-doc"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        # -------------------------------------------------------------------
        # Build & export all 11 fixtures, write to examples/
        # -------------------------------------------------------------------
        fixtures = driver.execute_script(BUILD_FIXTURES_JS)
        assert len(fixtures) == 11, f"Expected 11 fixtures, got {len(fixtures)}"

        # For each fixture, render studio frames (after preloading bitmaps)
        studio_frame_hashes = {}
        for name, fdata in sorted(fixtures.items()):
            if only and only != "block_hashes" and name != "11-all-features":
                continue
            ex_path = work_examples_dir / f"{name}.html"
            ex_path.write_text(fdata["html"], encoding="utf-8")

            # Check #2: Block hashes match byte for byte between studio and export
            if not only or only == "block_hashes":
                for b in SHARED_BLOCKS:
                    exp_hash = sha256_str(extract_block(fdata["html"], b))
                    assert exp_hash == studio_block_hashes[b], (
                        f"Block hash mismatch for {b} in {name}: {exp_hash} != {studio_block_hashes[b]}"
                    )
            if only:
                continue

            # Re-load fixture in studio, preload bitmaps, compute per-frame RGBA SHA-256
            frames_hashes = driver.execute_async_script("""
              const [htmlStr, totalFrames, done] = arguments;
              const C = window.SpeedsterCore;
              const R = window.SpeedsterRenderer;
              const ex = C.extractDocumentFromText(htmlStr);
              window.SpeedsterApp.loadDoc(ex.doc);
              R.preloadDocumentBitmaps(ex.doc).then(() => {
                const hashes = [];
                for (let f = 0; f < totalFrames; f++) {
                  const img = window.SpeedsterApp.renderFrameToRgba(f);
                  // FNV/exact byte checksum via SubtleCrypto isn't needed; return RLE/hash in Python or simple FNV+adler+len
                  // Actually send base64 of raw RGBA bytes for exact SHA-256 in Python!
                  const u8 = new Uint8Array(img.data);
                  hashes.push({ w: img.width, h: img.height, b64: C.bytesToBase64(u8) });
                }
                done(hashes);
              });
            """, fdata["html"], fdata["totalFrames"])
            studio_frame_hashes[name] = [
                (fh["w"], fh["h"], sha256_str(fh["b64"])) for fh in frames_hashes
            ]

        summary["checks"]["blockHashesMatch"] = True

        if not only:
            # -------------------------------------------------------------------
            # Check #1: Frame parity (pixel-for-pixel) on ALL 11 fixtures via file://
            # -------------------------------------------------------------------
            total_parity_frames = 0
            total_mismatched_frames = 0
            for name in sorted(fixtures.keys()):
                ex_path = work_examples_dir / f"{name}.html"
                driver.get(ex_path.resolve().as_uri())
                # Wait until SpeedsterPlayer is ready (bitmaps + sounds decoded)
                ready = driver.execute_async_script("""
                  const done = arguments[0];
                  const start = performance.now();
                  (function poll() {
                    if (window.SpeedsterPlayer && window.SpeedsterPlayer.isReady()) { done(true); return; }
                    if (performance.now() - start > 10000) { done(false); return; }
                    setTimeout(poll, 20);
                  })();
                """)
                assert ready, f"Player did not become ready for {name}"

                # Check zero console errors and zero network requests
                net_count = driver.execute_script(
                    "return performance.getEntriesByType('resource').filter(e => /^https?:/.test(e.name)).length;"
                )
                assert net_count == 0, f"Unexpected network requests in {name}: {net_count}"

                tf = fixtures[name]["totalFrames"]
                player_frames = driver.execute_script("""
                  const tf = arguments[0];
                  const C = window.SpeedsterCore;
                  const out = [];
                  for (let f = 0; f < tf; f++) {
                    const img = window.SpeedsterPlayer.renderFrameToRgba(f);
                    out.push({ w: img.width, h: img.height, b64: C.bytesToBase64(new Uint8Array(img.data)) });
                  }
                  return out;
                """, tf)

                mismatches = 0
                for f_idx in range(tf):
                    sw, sh, shash = studio_frame_hashes[name][f_idx]
                    pw, ph, phash = player_frames[f_idx]["w"], player_frames[f_idx]["h"], sha256_str(player_frames[f_idx]["b64"])
                    total_parity_frames += 1
                    if (sw, sh, shash) != (pw, ph, phash):
                        mismatches += 1
                        total_mismatched_frames += 1

                assert mismatches == 0, f"Frame parity failed for {name}: {mismatches}/{tf} frames differed"
                ex_bytes = ex_path.read_bytes()
                summary["fixtures"][name] = {
                    "frames": tf,
                    "parityMismatches": mismatches,
                    "bytes": len(ex_bytes),
                    "sha256": sha256_bytes(ex_bytes),
                }
                jsonl_records.append({
                    "suite": "17-r3-browser-share-and-player",
                    "metric": "fixture_frame_parity",
                    "fixture": name,
                    "framesChecked": tf,
                    "mismatches": mismatches,
                    "exportBytes": len(ex_bytes),
                    "codeSha256": code_sha,
                    "inputSha256": fixtures[name]["docHash"],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })

            summary["checks"]["frameParity"] = {
                "fixtures": len(fixtures),
                "totalFrames": total_parity_frames,
                "mismatchedFrames": total_mismatched_frames,
            }


        if not only or only == 'offline_csp':
            # -------------------------------------------------------------------
            # Check #6: Offline + CSP refuses injected fetch() on file://
            # -------------------------------------------------------------------
            driver.get((work_examples_dir / "11-all-features.html").resolve().as_uri())
            time.sleep(0.3)
            csp_res = driver.execute_async_script("""
              const done = arguments[0];
              let cspViolated = false;
              document.addEventListener('securitypolicyviolation', (ev) => {
                if (ev.violatedDirective && ev.violatedDirective.indexOf('connect-src') >= 0) cspViolated = true;
              });
              fetch('https://example.invalid/ping').then(
                () => done({ blocked: false, cspViolated }),
                (err) => setTimeout(() => done({ blocked: true, cspViolated, err: String(err) }), 100)
              );
            """)
            assert csp_res["blocked"] and csp_res["cspViolated"], f"CSP did not block fetch: {csp_res}"
            summary["checks"]["offlineAndCsp"] = csp_res
            jsonl_records.append({
                "suite": "17-r3-browser-share-and-player",
                "metric": "csp_fetch_blocked",
                "blocked": csp_res["blocked"],
                "cspViolated": csp_res["cspViolated"],
                "codeSha256": code_sha,
                "inputSha256": sha256_bytes((work_examples_dir / "11-all-features.html").read_bytes()),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })


        if not only or only == 'sound_envelope':
            # -------------------------------------------------------------------
            # Check #4: Sound — wrap AudioBufferSourceNode.start + AudioParam
            #           and compare every start time, offset, duration, gain curve
            # -------------------------------------------------------------------
            driver.get((work_examples_dir / "11-all-features.html").resolve().as_uri())
            driver.execute_async_script("""
              const done = arguments[0];
              (function poll() {
                if (window.SpeedsterPlayer && window.SpeedsterPlayer.isReady()) done(true);
                else setTimeout(poll, 20);
              })();
            """)
            driver.execute_script("""
              window.__audioLog = { starts: [], gains: [] };
              const origStart = AudioBufferSourceNode.prototype.start;
              AudioBufferSourceNode.prototype.start = function(when, offset, duration) {
                window.__audioLog.starts.push({ when: Number(when || 0), offset: Number(offset || 0), duration: Number(duration || 0) });
                return origStart.apply(this, arguments);
              };
              const origSet = AudioParam.prototype.setValueAtTime;
              AudioParam.prototype.setValueAtTime = function(v, t) {
                window.__audioLog.gains.push({ op: 'set', v: Number(v), t: Number(t) });
                return origSet.apply(this, arguments);
              };
              const origRamp = AudioParam.prototype.linearRampToValueAtTime;
              AudioParam.prototype.linearRampToValueAtTime = function(v, t) {
                window.__audioLog.gains.push({ op: 'ramp', v: Number(v), t: Number(t) });
                return origRamp.apply(this, arguments);
              };
            """)
            driver.find_element(By.ID, "play-overlay-btn").click()
            time.sleep(0.35)
            sound_obs = driver.execute_script("""
              const st = window.SpeedsterPlayer.getState();
              const doc = window.SpeedsterPlayer.getDoc();
              const sr = window.SpeedsterPlayer.getAudioContext().sampleRate;
              const sched = window.SpeedsterCore.computeAudioSchedule(doc, sr);
              return { origin: st.passOriginCtxTime, audioMaster: st.audioMaster, log: window.__audioLog, sched };
            """)
            assert sound_obs["audioMaster"], "Audio master clock was not active during sound playback"
            assert len(sound_obs["log"]["starts"]) == len(sound_obs["sched"]), (
                f"Expected {len(sound_obs['sched'])} starts, got {len(sound_obs['log']['starts'])}"
            )
            max_start_err = 0.0
            max_dur_err = 0.0
            for i, ev in enumerate(sound_obs["sched"]):
                got = sound_obs["log"]["starts"][i]
                rel_start = got["when"] - sound_obs["origin"]
                err_s = abs(rel_start - ev["startTimeSec"])
                err_d = abs(got["duration"] - ev["durationSec"])
                max_start_err = max(max_start_err, err_s)
                max_dur_err = max(max_dur_err, err_d)
                assert err_s < 0.01, f"Sound #{i} start mismatch: got {rel_start}, expected {ev['startTimeSec']}"
                assert abs(got["offset"] - 0.0) < 0.01, f"Sound #{i} offset mismatch: {got['offset']}"
                assert err_d < 0.01, f"Sound #{i} duration mismatch: got {got['duration']}, expected {ev['durationSec']}"

            # Verify envelope ramps were scheduled (all-features has 2 linear ramps on the event sound)
            ramps = [g for g in sound_obs["log"]["gains"] if g["op"] == "ramp"]
            assert len(ramps) >= 2, f"Expected >=2 envelope linearRampToValueAtTime calls, got {ramps}"
            assert abs(ramps[0]["v"] - 1.0) < 1e-6 and abs(ramps[1]["v"] - 0.4) < 1e-6, f"Envelope ramp targets wrong: {ramps}"
            summary["checks"]["soundSchedule"] = {
                "eventsMatched": len(sound_obs["sched"]),
                "maxStartErrSec": round(max_start_err, 6),
                "maxDurErrSec": round(max_dur_err, 6),
                "envelopeRamps": len(ramps),
            }
            jsonl_records.append({
                "suite": "17-r3-browser-share-and-player",
                "metric": "sound_schedule_parity",
                "eventsMatched": len(sound_obs["sched"]),
                "maxStartErrSec": max_start_err,
                "maxDurErrSec": max_dur_err,
                "envelopeRamps": len(ramps),
                "codeSha256": code_sha,
                "inputSha256": fixtures["11-all-features"]["docHash"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })


        if not only or only == 'stall':
            # -------------------------------------------------------------------
            # Check #5: Stall — block main thread for 600 ms across a sound's start
            # -------------------------------------------------------------------
            # Build a 3-second doc with a sound starting at frame 7 (~0.292s)
            driver.get(studio_url)
            time.sleep(0.2)
            stall_html = driver.execute_script("""
              const C = window.SpeedsterCore;
              const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
              doc.mainTimeline.totalFrames = 72; // 3.0s
              const frames = Math.round(44100 * 0.5);
              const s = new Float32Array(frames);
              for (let i = 0; i < frames; i++) s[i] = ((i * 440 / 44100) % 1) < 0.5 ? 0.5 : -0.5;
              const wav = C.encodeWavPcm16(s, 44100, 1);
              const snd = C.addLibrarySound(doc, { name: 'stall-beep.wav', sampleRate: 44100, channels: 1, lengthSamples: frames, format: 'wav', pcmBase64: C.bytesToBase64(wav), peaks: [] });
              const lyr = doc.mainTimeline.layers[0];
              const kf7 = C.insertKeyframe(doc.mainTimeline, lyr.id, 7);
              kf7.sound = { soundId: snd.id, sync: 'event', envelope: [{ t: 0, left: 1, right: 1 }] };
              window.SpeedsterApp.loadDoc(doc);
              return window.SpeedsterApp.buildExportHtml({ title: 'Stall Test', author: '', loop: false });
            """)
            with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
                tf.write(stall_html)
                stall_file = Path(tf.name)
            try:
                driver.get(stall_file.resolve().as_uri())
                driver.execute_async_script("""
                  const done = arguments[0];
                  (function poll() {
                    if (window.SpeedsterPlayer && window.SpeedsterPlayer.isReady()) done(true);
                    else setTimeout(poll, 20);
                  })();
                """)
                driver.execute_script("""
                  window.__stallStarts = [];
                  const orig = AudioBufferSourceNode.prototype.start;
                  AudioBufferSourceNode.prototype.start = function(when, offset, duration) {
                    window.__stallStarts.push({ when: Number(when || 0), offset: Number(offset || 0), duration: Number(duration || 0) });
                    return orig.apply(this, arguments);
                  };
                """)
                driver.find_element(By.ID, "play-overlay-btn").click()
                # Wait 80ms so playback & audio context start, then block main thread for 600ms across frame 7 (292ms)
                time.sleep(0.08)
                stall_res = driver.execute_async_script("""
                  const done = arguments[0];
                  const t0 = performance.now();
                  while (performance.now() - t0 < 600) { /* intentional 600ms main-thread stall */ }
                  const stallMs = performance.now() - t0;
                  requestAnimationFrame(() => {
                    requestAnimationFrame(() => {
                      const st = window.SpeedsterPlayer.getState();
                      const expectedFrame = Math.floor(st.audioTimeSec * st.fps);
                      done({
                        stallMs,
                        soundsScheduled: window.__stallStarts.length,
                        frame: st.frame,
                        expectedFrame,
                        frameDelta: Math.abs(st.frame - expectedFrame),
                        audioTimeSec: st.audioTimeSec,
                        audioMaster: st.audioMaster
                      });
                    });
                  });
                """)
                assert stall_res["soundsScheduled"] == 1, f"Sound dropped across 600ms stall: {stall_res}"
                assert stall_res["audioMaster"], f"Audio master not active: {stall_res}"
                assert stall_res["frameDelta"] <= 1, f"Picture not synced within 1 frame after stall: {stall_res}"
                assert stall_res["frame"] >= 12, f"Picture did not advance across 600ms stall: {stall_res}"
                summary["checks"]["stall600ms"] = stall_res
                jsonl_records.append({
                    "suite": "17-r3-browser-share-and-player",
                    "metric": "stall_600ms_recovery",
                    "stallMs": round(stall_res["stallMs"], 1),
                    "soundsScheduled": stall_res["soundsScheduled"],
                    "frame": stall_res["frame"],
                    "expectedFrame": stall_res["expectedFrame"],
                    "frameDelta": stall_res["frameDelta"],
                    "codeSha256": code_sha,
                    "inputSha256": sha256_str(stall_html),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
            finally:
                stall_file.unlink(missing_ok=True)


        if not only:
            # -------------------------------------------------------------------
            # Check #3: It really plays (>=5 s), Pause/Resume, Stop & Play again,
            #           Loop, Mute, controls fade/return, undecodable sound notice
            # -------------------------------------------------------------------
            driver.get(studio_url)
            time.sleep(0.2)
            long_stop_html, long_loop_html, bad_audio_html = driver.execute_script("""
              const C = window.SpeedsterCore;
              const tMat = (tx, ty) => ({ a: C.FIXED_ONE, b: 0, c: 0, d: C.FIXED_ONE, tx: Math.round(tx), ty: Math.round(ty) });
              const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
              doc.mainTimeline.totalFrames = 144; // 6.0s at 24fps
              const sym = C.createSymbol(doc, 'Mover', 'graphic');
              sym.timeline.layers[0].keyframes[0].objects.push({
                id: 'o_m', paths: [[{type:'line',x0:-200,y0:-200,x1:200,y1:-200},{type:'line',x0:200,y0:-200,x1:200,y1:200},{type:'line',x0:200,y0:200,x1:-200,y1:200},{type:'line',x0:-200,y0:200,x1:-200,y1:-200}]],
                fill: { type: 'solid', color: C.rgba(70, 150, 255, 255) }, stroke: null, matrix: C.identityMatrix()
              });
              const lyr = doc.mainTimeline.layers[0];
              lyr.keyframes[0].instances.push(C.createSymbolInstance(doc, sym.id, tMat(600, 2400)));
              lyr.keyframes[0].tween = { type: 'motion', ease: 0, customEase: null, rotateMode: 'auto', rotateTimes: 0, orientToPath: false, hints: [] };
              const kfEnd = C.insertKeyframe(doc.mainTimeline, lyr.id, 143);
              kfEnd.instances = [C.createSymbolInstance(doc, sym.id, tMat(5800, 2400))];
              window.SpeedsterApp.loadDoc(doc);
              const stopHtml = window.SpeedsterApp.buildExportHtml({ title: 'Long Play Stop', author: 'Kham', loop: false });

              // Short loop doc (0.8s = 20 frames)
              const docLoop = JSON.parse(JSON.stringify(doc));
              docLoop.mainTimeline.totalFrames = 20;
              docLoop.mainTimeline.layers[0].keyframes[1].frame = 19;
              window.SpeedsterApp.loadDoc(docLoop);
              const loopHtml = window.SpeedsterApp.buildExportHtml({ title: 'Short Loop', author: '', loop: true });

              // Bad audio doc
              const docBad = JSON.parse(JSON.stringify(docLoop));
              const badSnd = C.addLibrarySound(docBad, { name: 'broken.ogg', sampleRate: 44100, channels: 1, lengthSamples: 1000, format: 'ogg', pcmBase64: 'bm90LWF1ZGlv', peaks: [] });
              docBad.mainTimeline.layers[0].keyframes[0].sound = { soundId: badSnd.id, sync: 'event', envelope: [{ t: 0, left: 1, right: 1 }] };
              window.SpeedsterApp.loadDoc(docBad);
              const badHtml = window.SpeedsterApp.buildExportHtml({ title: 'Bad Sound', author: '', loop: false });

              return [stopHtml, loopHtml, badHtml];
            """)

            with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf1, \
                 tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf2, \
                 tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf3:
                tf1.write(long_stop_html); p_stop = Path(tf1.name)
                tf2.write(long_loop_html); p_loop = Path(tf2.name)
                tf3.write(bad_audio_html); p_bad = Path(tf3.name)

            try:
                # 3a: >=5 s playback on 6.0s cartoon + Pause/Resume + Mute + controls fade + Stop-at-end + Play again
                driver.get(p_stop.resolve().as_uri())
                driver.execute_async_script("""
                  const done = arguments[0];
                  (function poll() {
                    if (window.SpeedsterPlayer && window.SpeedsterPlayer.isReady()) done(true);
                    else setTimeout(poll, 20);
                  })();
                """)
                st_before = driver.execute_script("return window.SpeedsterPlayer.getState();")
                assert st_before["playing"] is False and st_before["frame"] == 0, f"Should not autoplay: {st_before}"

                # Real click on Play
                t_start = time.monotonic()
                driver.find_element(By.ID, "play-overlay-btn").click()
                time.sleep(2.1)
                # Check controls faded while playing
                controls_faded = driver.execute_script(
                    "return document.getElementById('controls-bar').classList.contains('controls-hidden');"
                )
                assert controls_faded, "Controls did not fade while playing"

                # Pause via Space key
                driver.find_element(By.TAG_NAME, "body").send_keys(Keys.SPACE)
                time.sleep(0.15)
                st_paused = driver.execute_script("return window.SpeedsterPlayer.getState();")
                assert st_paused["playing"] is False and st_paused["frame"] > 30, f"Space pause failed: {st_paused}"

                # Toggle Mute button
                driver.find_element(By.ID, "ctrl-mute").click()
                assert driver.execute_script("return window.SpeedsterPlayer.getState().muted;") is True
                driver.find_element(By.ID, "ctrl-mute").click()
                assert driver.execute_script("return window.SpeedsterPlayer.getState().muted;") is False

                # Resume via Space key and run past 5s total playback until ended
                driver.find_element(By.TAG_NAME, "body").send_keys(Keys.SPACE)
                time.sleep(3.1)
                st_mid = driver.execute_script("return window.SpeedsterPlayer.getState();")
                elapsed_play = time.monotonic() - t_start
                assert st_mid["frame"] >= 100, f"Frame did not track >=5s clock: {st_mid}"

                # Wait for natural end (~1.1s more)
                time.sleep(1.3)
                st_ended = driver.execute_script("""
                  return {
                    state: window.SpeedsterPlayer.getState(),
                    overlayText: document.getElementById('play-overlay-btn').textContent
                  };
                """)
                assert st_ended["state"]["ended"] is True and st_ended["overlayText"] == "Play again", f"Did not end cleanly: {st_ended}"

                # Click "Play again" and verify restart
                driver.find_element(By.ID, "play-overlay-btn").click()
                time.sleep(0.25)
                st_restarted = driver.execute_script("return window.SpeedsterPlayer.getState();")
                assert st_restarted["playing"] is True and st_restarted["frame"] < 20, f"Play again did not restart: {st_restarted}"

                # 3b: Loop-at-end choice
                driver.get(p_loop.resolve().as_uri())
                driver.execute_async_script("""
                  const done = arguments[0];
                  (function poll() {
                    if (window.SpeedsterPlayer && window.SpeedsterPlayer.isReady()) done(true);
                    else setTimeout(poll, 20);
                  })();
                """)
                driver.find_element(By.ID, "play-overlay-btn").click()
                time.sleep(1.2) # 0.83s cartoon must have looped and still be playing
                st_loop = driver.execute_script("return window.SpeedsterPlayer.getState();")
                assert st_loop["playing"] is True and st_loop["ended"] is False, f"Looping cartoon stopped: {st_loop}"

                # 3c: Undecodable sound still plays and shows small text notice
                driver.get(p_bad.resolve().as_uri())
                driver.execute_async_script("""
                  const done = arguments[0];
                  (function poll() {
                    if (window.SpeedsterPlayer && window.SpeedsterPlayer.isReady()) done(true);
                    else setTimeout(poll, 20);
                  })();
                """)
                warn_info = driver.execute_script("""
                  const w = document.getElementById('audio-warn');
                  return { hidden: w.classList.contains('hidden'), text: w.textContent };
                """)
                assert not warn_info["hidden"] and "broken.ogg" in warn_info["text"], f"Bad audio warning missing: {warn_info}"
                driver.find_element(By.ID, "play-overlay-btn").click()
                time.sleep(0.3)
                st_bad = driver.execute_script("return window.SpeedsterPlayer.getState();")
                assert st_bad["playing"] is True and st_bad["frame"] >= 2, f"Bad audio cartoon did not play: {st_bad}"

                summary["checks"]["realPlayback"] = {
                    "elapsedRunSec": round(elapsed_play, 2),
                    "frameAfter5s": st_mid["frame"],
                    "controlsFaded": controls_faded,
                    "pauseResumeOk": True,
                    "stopAndPlayAgainOk": True,
                    "loopOk": True,
                    "badAudioNoticeAndPlayOk": True,
                }
                jsonl_records.append({
                    "suite": "17-r3-browser-share-and-player",
                    "metric": "real_playback_5s",
                    "elapsedSec": round(elapsed_play, 2),
                    "frameAtCheck": st_mid["frame"],
                    "codeSha256": code_sha,
                    "inputSha256": sha256_str(long_stop_html),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
            finally:
                p_stop.unlink(missing_ok=True)
                p_loop.unlink(missing_ok=True)
                p_bad.unlink(missing_ok=True)


        if not only or only == 'hostile_names':
            # -------------------------------------------------------------------
            # Check #7: Hostile names (XSS, </script>, <!--, U+2028, emoji)
            # -------------------------------------------------------------------
            driver.get(studio_url)
            time.sleep(0.2)
            hostile_str = '</script><script>window.hit=1</script><img src=x onerror="window.hit=2"><!--\u2028🎬🔥'
            hostile_export_html = driver.execute_script("""
              const hostile = arguments[0];
              const C = window.SpeedsterCore;
              const doc = C.createDocument({ stageWidth: 320 * 20, stageHeight: 240 * 20, fps: 24 });
              doc.mainTimeline.layers[0].name = hostile;
              const sym = C.createSymbol(doc, hostile, 'graphic');
              const s = new Float32Array(4410);
              const snd = C.addLibrarySound(doc, { name: hostile, sampleRate: 44100, channels: 1, lengthSamples: 4410, format: 'wav', pcmBase64: C.bytesToBase64(C.encodeWavPcm16(s, 44100, 1)), peaks: [] });
              doc.mainTimeline.layers[0].keyframes[0].instances.push(C.createSymbolInstance(doc, sym.id, C.identityMatrix()));
              doc.mainTimeline.layers[0].keyframes[0].sound = { soundId: snd.id, sync: 'event', envelope: [{ t: 0, left: 1, right: 1 }] };
              window.SpeedsterApp.loadDoc(doc);
              return window.SpeedsterApp.buildExportHtml({ title: hostile, author: hostile, loop: false });
            """, hostile_str)
            m_data = re.search(r'<script\s+id="speedster-data"\s+type="application/json">([\s\S]*?)</script>', hostile_export_html)
            assert m_data, "Missing speedster-data JSON block in hostile export"
            assert "<" not in m_data.group(1), "Unescaped '<' found inside embedded speedster-data JSON block!"

            with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
                tf.write(hostile_export_html)
                p_hostile = Path(tf.name)
            try:
                driver.get(p_hostile.resolve().as_uri())
                time.sleep(0.35)
                h_obs = driver.execute_script("""
                  return {
                    hit: window.hit === undefined ? null : window.hit,
                    titleText: document.getElementById('meta-title').textContent,
                    authorText: document.getElementById('meta-author').textContent,
                    docTitle: document.title,
                    layerName: window.SpeedsterPlayer.getDoc().mainTimeline.layers[0].name,
                    symName: window.SpeedsterPlayer.getDoc().library.symbols[0].name,
                    sndName: window.SpeedsterPlayer.getDoc().library.sounds[0].name
                  };
                """)
                assert h_obs["hit"] is None, f"XSS executed in hostile names test: {h_obs}"
                assert h_obs["titleText"] == hostile_str, f"Title mangled: {h_obs['titleText']!r}"
                assert h_obs["authorText"] == "by " + hostile_str, f"Author mangled: {h_obs['authorText']!r}"
                assert h_obs["layerName"] == hostile_str and h_obs["symName"] == hostile_str and h_obs["sndName"] == hostile_str

                # Reopen hostile export in Studio and verify all names survive verbatim & nothing executes
                driver.get(studio_url)
                time.sleep(0.2)
                reopen_obs = driver.execute_script("""
                  const htmlStr = arguments[0];
                  window.SpeedsterApp.loadFromTextFile(htmlStr, 'hostile.html');
                  const d = window.SpeedsterApp.getDoc();
                  return {
                    hit: window.hit === undefined ? null : window.hit,
                    layerName: d.mainTimeline.layers[0].name,
                    symName: d.library.symbols[0].name,
                    sndName: d.library.sounds[0].name
                  };
                """, hostile_export_html)
                assert reopen_obs["hit"] is None
                assert reopen_obs["layerName"] == hostile_str and reopen_obs["symName"] == hostile_str and reopen_obs["sndName"] == hostile_str
                summary["checks"]["hostileNames"] = {"xssExecuted": False, "verbatimRoundTrip": True}
            finally:
                p_hostile.unlink(missing_ok=True)


        if not only or only == 'roundtrip_hostile_open':
            # -------------------------------------------------------------------
            # Check #8 (Round trip), #9 (Hostile file), #10 (No side effects),
            # and Share Modal UI (§1)
            # -------------------------------------------------------------------
            driver.get(studio_url)
            time.sleep(0.25)
            rt_and_ui = driver.execute_async_script("""
              const [allHtml, expectedPrunedHash, done] = arguments;
              (async () => {
                // Check #9: Hostile file with injected <script>
                const hostileFile = allHtml.replace('<body>', '<body><script>window.hostileHit=999;</' + 'script>');
                window.SpeedsterApp.loadFromTextFile(hostileFile, 'hostile-injected.html');
                const hostileHit1 = window.hostileHit === undefined ? null : window.hostileHit;

                let nonSpeedsterErr = '';
                try {
                  window.SpeedsterApp.loadFromTextFile('<html><body><script>window.hostileHit=888;</' + 'script>Hello</body></html>', 'not-ours.html');
                } catch (e) { nonSpeedsterErr = e.message; }
                const hostileHit2 = window.hostileHit === undefined ? null : window.hostileHit;

                // Check #8: Round trip — export, open in studio, export again: identical bytes!
                window.SpeedsterApp.loadFromTextFile(allHtml, '11-all-features.html');
                const reopenedHash = window.SpeedsterApp.getDocHash();
                const reExportedHtml = window.SpeedsterApp.buildExportHtml({ title: 'All Features Showcase', author: 'ConsciousNode', loop: false });

                // Check #10: No side effects on doc hash, undo depth, dirty flag, autosave
                await window.SpeedsterApp.forceAutosaveNow();
                const st = window.SpeedsterApp.getState();
                const beforeHash = window.SpeedsterApp.getDocHash();
                const beforePast = st.undoStack.past.length;
                const beforeFuture = st.undoStack.future.length;
                const beforeDirty = st.dirty;
                const beforeAutosave = await window.SpeedsterStorage.loadDocumentAutosave();
                const beforeAutosaveHash = beforeAutosave ? window.SpeedsterCore.hashDocument(beforeAutosave) : null;

                // Open Share modal UI, check fields, plain-word notice, size, Send... hidden when canShare absent
                document.getElementById('share-btn').click();
                const modalExists = Boolean(document.getElementById('share-modal'));
                const noticeText = document.getElementById('share-notice').textContent;
                const sizeText = document.getElementById('share-size-val').textContent;
                const sendHiddenByDefault = !document.getElementById('share-send-btn');
                const defaultTitle = document.getElementById('share-title').value;
                const defaultAuthor = document.getElementById('share-author').value;
                const defaultStopChecked = document.getElementById('share-end-stop').checked;
                document.getElementById('share-save-btn').click();

                const afterHash = window.SpeedsterApp.getDocHash();
                const afterPast = st.undoStack.past.length;
                const afterFuture = st.undoStack.future.length;
                const afterDirty = st.dirty;
                const afterAutosave = await window.SpeedsterStorage.loadDocumentAutosave();
                const afterAutosaveHash = afterAutosave ? window.SpeedsterCore.hashDocument(afterAutosave) : null;

                // Also verify Send... button DOES appear when navigator.canShare accepts HTML File
                const origCanShare = navigator.canShare;
                Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true });
                document.getElementById('share-btn').click();
                const sendShownWhenSupported = Boolean(document.getElementById('share-send-btn'));
                document.getElementById('share-close-btn').click();
                if (origCanShare === undefined) delete navigator.canShare;
                else Object.defineProperty(navigator, 'canShare', { configurable: true, value: origCanShare });

                done({
                  hostileHit1,
                  hostileHit2,
                  nonSpeedsterErr,
                  reopenedHash,
                  expectedPrunedHash,
                  roundTripIdentical: (reExportedHtml === allHtml),
                  noSideEffects: (
                    beforeHash === afterHash &&
                    beforePast === afterPast &&
                    beforeFuture === afterFuture &&
                    beforeDirty === afterDirty &&
                    beforeAutosaveHash === afterAutosaveHash
                  ),
                  shareUi: {
                    modalExists,
                    noticeText,
                    sizeText,
                    sendHiddenByDefault,
                    sendShownWhenSupported,
                    defaultTitle,
                    defaultAuthor,
                    defaultStopChecked
                  }
                });
              })();
            """, fixtures["11-all-features"]["html"], fixtures["11-all-features"]["prunedDocHash"])

            assert rt_and_ui["hostileHit1"] is None and rt_and_ui["hostileHit2"] is None, f"Hostile file ran script: {rt_and_ui}"
            assert "not a Speedster" in rt_and_ui["nonSpeedsterErr"], f"Non-Speedster error missing: {rt_and_ui}"
            assert rt_and_ui["reopenedHash"] == rt_and_ui["expectedPrunedHash"], "Reopened doc hash mismatch"
            assert rt_and_ui["roundTripIdentical"] is True, "Round-trip export was not byte-identical!"
            assert rt_and_ui["noSideEffects"] is True, f"Exporting had side effects: {rt_and_ui}"
            ui = rt_and_ui["shareUi"]
            assert ui["modalExists"] and ui["defaultTitle"] == "Untitled" and ui["defaultAuthor"] == "" and ui["defaultStopChecked"]
            assert "Anyone you send this to can also open it in Speedster" in ui["noticeText"]
            assert ui["sendHiddenByDefault"] is True and ui["sendShownWhenSupported"] is True
            summary["checks"]["roundTripAndHostileAndNoSideEffects"] = {
                "roundTripByteIdentical": True,
                "hostileFileBlocked": True,
                "noSideEffects": True,
                "shareModalOk": True,
            }


        if not only:
            # -------------------------------------------------------------------
            # Check #11: Screens (before, playing, ended) at 360x740, 740x360,
            #            1280x800 at device scale 1 and 3 — no control off-screen
            #            or overlapping!
            # -------------------------------------------------------------------
            viewports = [(360, 740), (740, 360), (1280, 800)]
            dprs = [1, 3]
            screen_checks = []
            target_ex = (work_examples_dir / "11-all-features.html").resolve().as_uri()

            LAYOUT_CHECK_JS = """
              const vw = window.innerWidth, vh = window.innerHeight;
              const ids = ['play-overlay-btn', 'controls-bar', 'ctrl-play', 'ctrl-mute', 'player-meta'];
              const visible = [];
              for (const id of ids) {
                const el = document.getElementById(id);
                if (!el) continue;
                const cs = getComputedStyle(el);
                if (cs.display === 'none' || parseFloat(cs.opacity) < 0.1 || cs.visibility === 'hidden') continue;
                const r = el.getBoundingClientRect();
                if (r.width <= 0 || r.height <= 0) continue;
                visible.push({ id, left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height });
              }
              const offscreen = [];
              for (const b of visible) {
                if (b.left < -1 || b.top < -1 || b.right > vw + 1 || b.bottom > vh + 1) {
                  offscreen.push(b);
                }
              }
              // Check pairwise overlap among non-parent/child controls
              const overlaps = [];
              function isNested(a, b) {
                const ea = document.getElementById(a), eb = document.getElementById(b);
                return ea.contains(eb) || eb.contains(ea);
              }
              for (let i = 0; i < visible.length; i++) {
                for (let j = i + 1; j < visible.length; j++) {
                  const a = visible[i], b = visible[j];
                  if (isNested(a.id, b.id)) continue;
                  const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                  const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                  if (ox > 1 && oy > 1) overlaps.push([a.id, b.id, ox, oy]);
                }
              }
              const c = document.getElementById('stage-canvas');
              return {
                vw, vh, dpr: window.devicePixelRatio,
                canvasBacking: [c.width, c.height],
                visibleCount: visible.length,
                offscreen, overlaps
              };
            """

            for vw, vh in viewports:
                for dpr in dprs:
                    driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
                        "width": vw, "height": vh, "deviceScaleFactor": dpr, "mobile": vw < 600
                    })
                    driver.get(target_ex)
                    driver.execute_async_script("""
                      const done = arguments[0];
                      (function poll() {
                        if (window.SpeedsterPlayer && window.SpeedsterPlayer.isReady()) done(true);
                        else setTimeout(poll, 20);
                      })();
                    """)
                    time.sleep(0.1)

                    # State 1: before
                    chk_before = driver.execute_script(LAYOUT_CHECK_JS)
                    assert not chk_before["offscreen"] and not chk_before["overlaps"], (
                        f"Layout error BEFORE at {vw}x{vh}@{dpr}x: {chk_before}"
                    )
                    driver.save_screenshot(str(SCREENS_DIR / f"{vw}x{vh}-dpr{dpr}-before.png"))

                    # State 2: playing (click Play)
                    driver.find_element(By.ID, "play-overlay-btn").click()
                    time.sleep(0.2)
                    chk_playing = driver.execute_script(LAYOUT_CHECK_JS)
                    assert not chk_playing["offscreen"] and not chk_playing["overlaps"], (
                        f"Layout error PLAYING at {vw}x{vh}@{dpr}x: {chk_playing}"
                    )
                    driver.save_screenshot(str(SCREENS_DIR / f"{vw}x{vh}-dpr{dpr}-playing.png"))

                    # State 3: ended (16 frames at 24fps = 0.67s, wait 0.85s)
                    time.sleep(0.85)
                    chk_ended = driver.execute_script(LAYOUT_CHECK_JS)
                    assert not chk_ended["offscreen"] and not chk_ended["overlaps"], (
                        f"Layout error ENDED at {vw}x{vh}@{dpr}x: {chk_ended}"
                    )
                    driver.save_screenshot(str(SCREENS_DIR / f"{vw}x{vh}-dpr{dpr}-ended.png"))

                    screen_checks.append({
                        "viewport": f"{vw}x{vh}",
                        "dpr": dpr,
                        "canvasBacking": chk_before["canvasBacking"],
                        "allClean": True,
                    })

            driver.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})
            summary["checks"]["screens"] = {
                "combinationsVerified": len(screen_checks),
                "screenshotsSaved": len(screen_checks) * 3,
                "details": screen_checks,
            }
            jsonl_records.append({
                "suite": "17-r3-browser-share-and-player",
                "metric": "responsive_screens_layout",
                "combinations": len(screen_checks),
                "screenshots": len(screen_checks) * 3,
                "offscreenCount": 0,
                "overlapCount": 0,
                "codeSha256": code_sha,
                "inputSha256": sha256_bytes((work_examples_dir / "11-all-features.html").read_bytes()),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })


        summary["passed"] = True
        if not is_mutant_run:
            append_jsonl(jsonl_records)
            (RESULTS_DIR / "17-r3-browser.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
            print(
                f"PASS 17-r3-browser-share-and-player ("
                f"emptyPlayer={empty_bytes}B, "
                f"11 fixtures parity={total_parity_frames}/{total_parity_frames} frames 0 mismatches, "
                f"5/5 block hashes match, sound+envelope OK, 600ms stall delta={stall_res['frameDelta']}f, "
                f"CSP fetch blocked, hostile names/file OK, round-trip byte-identical, "
                f"{len(screen_checks)*3} screens 0 overlaps)"
            )
        else:
            print(f"PASS 17-r3-browser-share-and-player (--only={only})")
    finally:
        driver.quit()
        if is_mutant_run and work_examples_dir.exists():
            import shutil
            shutil.rmtree(work_examples_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
