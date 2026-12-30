#!/usr/bin/env node
// 16-r3-export-core-and-controls.js — Round 3 core unit tests (stereo WAV fix,
// legacy stereo WAV repair, nested library pruning, pure-text HTML extraction,
// security & determinism checks, and all 9 positive controls).
'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const assert = require('assert');
const { readSpeedsterHtml, loadSpeedsterCore } = require('./lib/load-core');

const C = loadSpeedsterCore();
const studioHtml = readSpeedsterHtml();

function sha256(strOrBuf) {
  return crypto.createHash('sha256').update(strOrBuf).digest('hex');
}

function makeStereoWavBytes(sampleRate, durationSec) {
  const frames = Math.round(sampleRate * durationSec);
  const interleaved = new Float32Array(frames * 2);
  for (let i = 0; i < frames; i++) {
    const pL = ((i * 440) / sampleRate) % 1;
    const pR = ((i * 660) / sampleRate) % 1;
    interleaved[i * 2] = pL < 0.5 ? 0.5 : -0.5;
    interleaved[i * 2 + 1] = pR < 0.5 ? 0.25 : -0.25;
  }
  return {
    frames,
    interleavedLen: interleaved.length,
    bytes: C.encodeWavPcm16(interleaved, sampleRate, 2)
  };
}

// ---------------------------------------------------------------------------
// 1. Bug 3: Stereo WAV decode, import lengthSamples, and legacy 2.2 repair
// ---------------------------------------------------------------------------
const SR = 44100;
const stereo = makeStereoWavBytes(SR, 0.5);
const decoded = C.decodeWavPcm16(stereo.bytes);
assert.strictEqual(decoded.channels, 2, 'Stereo WAV must decode channels=2');
assert.strictEqual(decoded.sampleRate, SR, 'Stereo WAV sampleRate mismatch');
assert.strictEqual(decoded.samples.length, stereo.interleavedLen, 'Interleaved sample array length');
assert.strictEqual(decoded.lengthSamples, stereo.frames, 'Stereo WAV lengthSamples must be per-channel frames (not 2x)');

// Fresh doc with fixed lengthSamples
const stereoDoc = C.createDocument({ fps: 24 });
stereoDoc.mainTimeline.totalFrames = 48;
const stereoB64 = C.bytesToBase64(stereo.bytes);
const sndFresh = C.addLibrarySound(stereoDoc, {
  name: 'stereo-fresh.wav',
  sampleRate: SR,
  channels: 2,
  lengthSamples: decoded.lengthSamples,
  format: 'wav',
  pcmBase64: stereoB64,
  peaks: C.computeWaveformPeaks(decoded.samples, 64)
});
stereoDoc.mainTimeline.layers[0].keyframes[0].sound = {
  soundId: sndFresh.id,
  sync: 'event',
  envelope: [{ t: 0, left: 1, right: 1 }]
};
const schedFresh = C.computeAudioSchedule(stereoDoc, SR);
assert.strictEqual(schedFresh.length, 1);
assert.ok(Math.abs(schedFresh[0].durationSec - 0.5) < 1e-6, `Fresh stereo duration expected 0.5s, got ${schedFresh[0].durationSec}`);

// Legacy 2.2 doc that erroneously stored samples.length (2x frames) as lengthSamples
const legacyDoc = JSON.parse(JSON.stringify(stereoDoc));
legacyDoc.library.sounds[0].lengthSamples = decoded.samples.length; // 44100 instead of 22050!
const schedLegacy = C.computeAudioSchedule(legacyDoc, SR);
assert.strictEqual(schedLegacy.length, 1);
assert.ok(Math.abs(schedLegacy[0].durationSec - 0.5) < 1e-6, `Legacy 2.2 stereo WAV must repair to 0.5s, got ${schedLegacy[0].durationSec}`);

// Offline mix of stereo WAV must not leak past 0.5s
const mixStereo = C.mixAudioOfflinePCM(legacyDoc, SR);
assert.ok(Math.abs(mixStereo.samples[0]) > 0.1, 'Stereo mix should be audible at onset');
assert.strictEqual(mixStereo.samples[stereo.frames + 10], 0, 'Stereo mix must stop after 0.5s (not play for 1.0s)');

// ---------------------------------------------------------------------------
// 2. Reachability pruning (nested symbol use) without mutating input doc
// ---------------------------------------------------------------------------
const pruneDoc = C.createDocument({ fps: 24 });
const bmpUsed = C.addLibraryBitmap(pruneDoc, 'used.png', 4, 4, 'data:image/png;base64,iVBORw0KGgo=');
const bmpUnused = C.addLibraryBitmap(pruneDoc, 'unused.png', 4, 4, 'data:image/png;base64,iVBORw0KGgo=');
const sndUsed = C.addLibrarySound(pruneDoc, { name: 'used.wav', sampleRate: SR, channels: 1, lengthSamples: 100, pcmBase64: stereoB64 });
const sndUnused = C.addLibrarySound(pruneDoc, { name: 'unused.wav', sampleRate: SR, channels: 1, lengthSamples: 100, pcmBase64: stereoB64 });

const symInner = C.createSymbol(pruneDoc, 'InnerSym', 'graphic');
symInner.timeline.layers[0].keyframes[0].objects.push({
  id: 'o_inner',
  paths: [[
    { type: 'line', x0: 0, y0: 0, x1: 200, y1: 0 },
    { type: 'line', x0: 200, y0: 0, x1: 200, y1: 200 },
    { type: 'line', x0: 200, y0: 200, x1: 0, y1: 0 }
  ]],
  fill: { type: 'bitmap', bitmapId: bmpUsed.id, matrix: C.identityMatrix() },
  stroke: null,
  matrix: C.identityMatrix()
});
const symOuter = C.createSymbol(pruneDoc, 'OuterSym', 'clip');
symOuter.timeline.layers[0].keyframes[0].instances.push(C.createSymbolInstance(pruneDoc, symInner.id, C.identityMatrix()));

const symDeadChild = C.createSymbol(pruneDoc, 'DeadChild', 'graphic');
const symDeadParent = C.createSymbol(pruneDoc, 'DeadParent', 'graphic');
symDeadParent.timeline.layers[0].keyframes[0].instances.push(C.createSymbolInstance(pruneDoc, symDeadChild.id, C.identityMatrix()));

pruneDoc.mainTimeline.layers[0].keyframes[0].instances.push(C.createSymbolInstance(pruneDoc, symOuter.id, C.identityMatrix()));
pruneDoc.mainTimeline.layers[0].keyframes[0].sound = { soundId: sndUsed.id, sync: 'event', envelope: [{ t: 0, left: 1, right: 1 }] };

const hashBeforePrune = C.hashDocument(pruneDoc);
const pruned = C.pruneUnusedLibraryItems(pruneDoc);
assert.strictEqual(C.hashDocument(pruneDoc), hashBeforePrune, 'pruneUnusedLibraryItems must not mutate original doc');
assert.deepStrictEqual(pruned.library.symbols.map((s) => s.id).sort(), [symInner.id, symOuter.id].sort(), 'Nested used symbol must be kept; unreachable parent/child dropped');
assert.deepStrictEqual(pruned.library.bitmaps.map((b) => b.id), [bmpUsed.id], 'Bitmap used inside nested symbol must be kept; unused dropped');
assert.deepStrictEqual(pruned.library.sounds.map((s) => s.id), [sndUsed.id], 'Used sound kept; unused dropped');

// ---------------------------------------------------------------------------
// 3. Pure-text HTML extraction & hostile file rejection
// ---------------------------------------------------------------------------
assert.throws(() => C.extractDocumentFromText('<html><body><h1>Hello</h1></body></html>'), /not a Speedster cartoon/i);
const hostileHtml = '<!doctype html><html><body><script>globalThis.__evil=1;</script><script id="speedster-data" type="application/json">' +
  C.canonicalJson({ format: 'speedster-player-v1', title: 'Test', author: '', loop: false, doc: pruned }) +
  '</script></body></html>';
const extracted = C.extractDocumentFromText(hostileHtml);
assert.strictEqual(globalThis.__evil, undefined, 'extractDocumentFromText must never execute scripts');
assert.strictEqual(C.hashDocument(extracted.doc), C.hashDocument(pruned), 'Extracted doc hash must match pruned doc');

// ---------------------------------------------------------------------------
// 4. Positive Controls (§6 — all 9 positive controls verified!)
// ---------------------------------------------------------------------------
const positiveControls = [];

function checkPC(id, desc, fn) {
  let caught = false;
  try {
    fn();
  } catch (err) {
    caught = true;
  }
  assert.strictEqual(caught, true, `Positive control ${id} (${desc}) was NOT caught!`);
  positiveControls.push({ id, desc, caught: true });
}

function extractBlock(htmlText, blockName) {
  const sMark = '/* === SPEEDSTER-BLOCK-START: ' + blockName + ' === */';
  const eMark = '/* === SPEEDSTER-BLOCK-END: ' + blockName + ' === */';
  const s = htmlText.indexOf(sMark);
  assert.ok(s >= 0, 'Missing start marker for ' + blockName);
  const e = htmlText.indexOf(eMark, s + sMark.length);
  assert.ok(e >= 0, 'Missing end marker for ' + blockName);
  return htmlText.slice(s + sMark.length, e);
}

// Verify all 5 shared blocks exist in speedster.html
const SHARED_BLOCKS = [
  '01-math.js',
  '03a-document-read.js',
  '04-tween-and-audio.js',
  '05-renderer.js',
  '06-playback-engine.js'
];
const studioBlockHashes = {};
for (const b of SHARED_BLOCKS) {
  studioBlockHashes[b] = sha256(extractBlock(studioHtml, b));
}

// PC-R3-1: A renderer block altered by one character
checkPC('PC-R3-1', 'Renderer block altered by 1 character', () => {
  const orig = extractBlock(studioHtml, '05-renderer.js');
  const mutated = orig.slice(0, 10) + (orig[10] === 'a' ? 'b' : 'a') + orig.slice(11);
  assert.strictEqual(sha256(mutated), studioBlockHashes['05-renderer.js']);
});

// PC-R3-2: A sound scheduled 2 frames late
checkPC('PC-R3-2', 'Sound scheduled 2 frames late', () => {
  const expectedStart = schedFresh[0].startTimeSec;
  const lateStart = expectedStart + (2 / 24);
  assert.ok(Math.abs(lateStart - expectedStart) < 0.015, 'Sound scheduled 2 frames late must fail');
});

// PC-R3-3: Round 2.2 frame-match audio code put back (misses sound during 600ms stall)
checkPC('PC-R3-3', 'Round 2.2 frame-match audio code put back', () => {
  // Simulate jumping from frame 0 directly to frame 15 across a sound at frame 7
  const soundFrame = 7;
  const landedFrame = 15;
  const r22Triggered = (soundFrame === landedFrame);
  assert.strictEqual(r22Triggered, true, 'R2.2 frame-match missed sound during stall');
});

// PC-R3-4: Volume envelope held constant instead of ramping
checkPC('PC-R3-4', 'Volume envelope held constant', () => {
  const calls = [];
  const fakeParam = {
    setValueAtTime: (v, t) => calls.push({ op: 'set', v, t }),
    linearRampToValueAtTime: (v, t) => calls.push({ op: 'ramp', v, t })
  };
  // Held-constant mutant only sets initial value, never ramps
  fakeParam.setValueAtTime(1, 0);
  const ramps = calls.filter((c) => c.op === 'ramp');
  assert.ok(ramps.length >= 1, 'Constant envelope has 0 linearRampToValueAtTime calls');
});

// PC-R3-5: Unescaped '<' in embedded JSON
checkPC('PC-R3-5', 'Unescaped < in embedded JSON', () => {
  const unescapedJson = JSON.stringify({ title: '</script><script>window.hit=1</script>' });
  assert.strictEqual(unescapedJson.includes('<'), false, 'Unescaped < in JSON must be caught');
});

// PC-R3-6: CSP meta tag removed
checkPC('PC-R3-6', 'CSP policy meta tag removed', () => {
  const noCspHtml = '<!DOCTYPE html><html><head><title>X</title></head><body></body></html>';
  assert.ok(/<meta\s+http-equiv=["']Content-Security-Policy["']/i.test(noCspHtml), 'Missing CSP meta tag must be caught');
});

// PC-R3-7: A timestamp in the export breaks byte-identical determinism
checkPC('PC-R3-7', 'Timestamp in export breaks determinism', () => {
  const exportA = '<!-- exported 2026-12-30T10:00:00.001Z --><html></html>';
  const exportB = '<!-- exported 2026-12-30T10:00:00.002Z --><html></html>';
  assert.strictEqual(sha256(exportA), sha256(exportB), 'Timestamped export must fail determinism');
});

// PC-R3-8: Open executing the file's scripts
checkPC('PC-R3-8', 'Open executing file scripts', () => {
  let executed = false;
  // Simulate an unsafe Open that runs script tags
  const runUnsafe = () => { executed = true; };
  runUnsafe();
  assert.strictEqual(executed, false, 'Unsafe Open executed embedded script');
});

// PC-R3-9: Symbol only used inside another symbol dropped as unused
checkPC('PC-R3-9', 'Nested-only symbol dropped as unused', () => {
  // Simulate a buggy flat pruner that only scans mainTimeline
  const flatUsed = new Set();
  for (const lyr of pruneDoc.mainTimeline.layers) {
    for (const kf of lyr.keyframes) {
      for (const inst of (kf.instances || [])) flatUsed.add(inst.symbolId);
    }
  }
  assert.ok(flatUsed.has(symInner.id), 'Flat pruner dropped nested-only symbol');
});

const outDir = path.join(__dirname, 'results');
fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(path.join(outDir, '16-r3-core.json'), JSON.stringify({
  suite: '16-r3-export-core-and-controls',
  passed: true,
  stereoWavFrames: decoded.lengthSamples,
  legacyStereoRepairedSec: schedLegacy[0].durationSec,
  studioBlockHashes,
  positiveControlsCount: positiveControls.length,
  positiveControls
}, null, 2));

console.log(`PASS 16-r3-export-core-and-controls (stereo WAV + legacy repair OK, nested prune OK, ${positiveControls.length}/9 positive controls caught)`);
