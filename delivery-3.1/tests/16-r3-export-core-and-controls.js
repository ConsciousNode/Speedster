#!/usr/bin/env node
// 16-r3-export-core-and-controls.js — Round 3 / 3.1 core unit tests:
//   - Stereo WAV decode, import lengthSamples, legacy 2.2 repair, offline mix
//   - Reachability pruning (nested symbol use) without mutating input doc
//   - Pure-text HTML extraction & hostile file rejection
//   - Non-data:image/ bitmap URL rejection (Fix 2) in both JSON and HTML
//   - Studio CSP policy presence (Fix 2) and clipClockFrame removal (Fix 1)
// Supports optional `--studio <path>` for Suite 18 real mutation positive controls.
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const crypto = require('crypto');
const assert = require('assert');
const { getHtmlPath, extractCoreSource } = require('./lib/load-core');

function parseArgs(argv) {
  let studioPath = getHtmlPath();
  let skipWrite = false;
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === '--studio' && argv[i + 1]) {
      studioPath = path.resolve(argv[i + 1]);
      skipWrite = true;
      i++;
    }
  }
  return { studioPath, skipWrite };
}

function loadCoreFromHtml(html) {
  const code = extractCoreSource(html);
  const ctx = {
    console, Math, Number, BigInt, Array, Object, Map, Set,
    Uint8Array, Int32Array, Float32Array, ArrayBuffer, DataView,
    JSON, String, Error, Buffer, parseInt, parseFloat, isNaN, isFinite
  };
  ctx.window = ctx;
  ctx.globalThis = ctx;
  vm.runInNewContext(code, ctx);
  return ctx.SpeedsterCore;
}

function sha256(strOrBuf) {
  return crypto.createHash('sha256').update(strOrBuf).digest('hex');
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

const { studioPath, skipWrite } = parseArgs(process.argv);
const studioHtml = fs.readFileSync(studioPath, 'utf8');
const C = loadCoreFromHtml(studioHtml);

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
// 4. Fix 2: Reject non-data:image/ bitmap URLs in JSON and HTML + studio CSP
// ---------------------------------------------------------------------------
const badUrls = [
  'http://tracker.invalid/seen.png',
  'https://example.invalid/pic.png',
  'file:///etc/passwd',
  'javascript:alert(1)',
  'data:text/html,<script>alert(1)</script>',
  ''
];
for (const badUrl of badUrls) {
  const badDoc = C.createDocument({ fps: 24 });
  C.addLibraryBitmap(badDoc, 'bad.png', 16, 16, badUrl);
  const v = C.validateDocument(badDoc);
  assert.strictEqual(v.ok, false, `validateDocument must reject bitmap URL: ${badUrl}`);
  assert.throws(
    () => C.extractDocumentFromText(JSON.stringify(badDoc)),
    /data:image\//i,
    `JSON extractDocumentFromText must reject bitmap URL: ${badUrl}`
  );
  const badHtml = '<!doctype html><html><body><script id="speedster-data" type="application/json">' +
    JSON.stringify({ format: 'speedster-player-v1', title: 'Bad', author: '', loop: false, doc: badDoc }).replace(/</g, '\\u003c') +
    '</script></body></html>';
  assert.throws(
    () => C.extractDocumentFromText(badHtml),
    /data:image\//i,
    `HTML extractDocumentFromText must reject bitmap URL: ${badUrl}`
  );
}

// Studio CSP meta tag check
const headMatch = studioHtml.match(/<head>([\s\S]*?)<\/head>/i);
assert.ok(headMatch, 'speedster.html must have a <head>');
const cspMatch = headMatch[1].match(/<meta\s+http-equiv=["']Content-Security-Policy["']\s+content="([^"]+)"/i);
assert.ok(cspMatch, 'speedster.html <head> must contain a Content-Security-Policy meta tag');
const studioCsp = cspMatch[1];
assert.ok(studioCsp.includes("connect-src 'none'"), 'Studio CSP must include connect-src none');
assert.ok(/img-src\s+[^;]*data:/.test(studioCsp) && !/img-src\s+[^;]*(http|https|\*)/.test(studioCsp), 'Studio CSP img-src must allow only data:/blob:');
assert.ok(/worker-src\s+[^;]*blob:/.test(studioCsp), 'Studio CSP must allow blob: workers');

// ---------------------------------------------------------------------------
// 5. Fix 1: clipClockFrame completely removed; shared blocks intact
// ---------------------------------------------------------------------------
assert.strictEqual(studioHtml.includes('clipClockFrame'), false, 'clipClockFrame must be completely removed from speedster.html');
const rendererBlock = extractBlock(studioHtml, '05-renderer.js');
assert.ok(rendererBlock.includes('computeInstanceElapsedOnLayer'), '05-renderer.js must define computeInstanceElapsedOnLayer');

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

if (!skipWrite) {
  const outDir = path.join(__dirname, 'results');
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(path.join(outDir, '16-r3-core.json'), JSON.stringify({
    suite: '16-r3-export-core-and-controls',
    passed: true,
    stereoWavFrames: decoded.lengthSamples,
    legacyStereoRepairedSec: schedLegacy[0].durationSec,
    rejectedBadBitmapUrlsCount: badUrls.length,
    studioCspPresent: true,
    clipClockFrameRemoved: true,
    studioBlockHashes
  }, null, 2));
}

console.log(`PASS 16-r3-export-core-and-controls (stereo WAV + legacy repair OK, nested prune OK, ${badUrls.length} bad bitmap URLs rejected, studio CSP OK, clipClockFrame removed)`);
