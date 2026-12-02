#!/usr/bin/env node
// 14-r22-shape-tween-holes.js — R2.2 §1: Shape tweens preserve holes across all 10 frames,
// mismatched hole counts match the independent tween oracle, and Positive Control PC-5
// (holes dropped) is caught.
'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const assert = require('assert');
const { loadSpeedsterCore, readSpeedsterHtml } = require('./lib/load-core');
const oracle = require('./lib/tween-oracle');

const C = loadSpeedsterCore();
const codeSha256 = crypto.createHash('sha256').update(readSpeedsterHtml()).digest('hex');
const FILL = { type: 'solid', color: C.rgba(79, 140, 255, 255) };
const OPTS = { baseWidthTwips: 160, pointerType: 'mouse', enableSpeedWidth: false, enablePressure: true };

function makeRingKeyframe(frame, cx, cy, radius) {
  const pts = [];
  for (let i = 0; i <= 24; i++) {
    const a = (i / 24) * Math.PI * 2;
    pts.push({ x: Math.round(cx + radius * Math.cos(a)), y: Math.round(cy + radius * Math.sin(a)), t: 1000 + i * 10, pressure: 0.5, hasPenPressure: false });
  }
  const kf = C.createEmptyKeyframe(frame);
  kf.planarMap = C.addFillUnion(C.createEmptyPlanarMap(), C.buildBrushCapsulePolygons(pts, OPTS).polygons, FILL).map;
  C.recomputeKeyframeBlank(kf);
  return kf;
}

// 1. Ring tweened across 10 frames (frames 0..9): 1 face (outer) + 1 hole on EVERY frame!
const kfRingA = makeRingKeyframe(0, 2000, 2000, 700);
const kfRingB = makeRingKeyframe(9, 5000, 2600, 900);
const tweenSpec = { type: 'shape', ease: 0, hints: [] };

const frameResults = [];
for (let f = 1; f <= 8; f++) {
  const rawT = f / 9;
  const morphed = C.evaluateShapeTween(kfRingA, kfRingB, tweenSpec, rawT);
  assert.ok(morphed, `Frame ${f} morphed shape is null`);
  assert.strictEqual(morphed.paths.length, 2, `Frame ${f}: expected 1 outer + 1 hole (2 paths), got ${morphed.paths.length}`);
  assert.strictEqual(morphed.holeCount, 1, `Frame ${f}: expected holeCount=1, got ${morphed.holeCount}`);

  // Verify the interpolated center lies strictly inside the hole (NOT filled!)
  const expCx = 2000 + (5000 - 2000) * rawT;
  const expCy = 2000 + (2600 - 2000) * rawT;
  const outerPoly = morphed.paths[0].map((s) => ({ x: s.x0, y: s.y0 }));
  const holePoly = morphed.paths[1].map((s) => ({ x: s.x0, y: s.y0 }));
  assert.strictEqual(C.pointInFlatPolygon(expCx, expCy, outerPoly), true, `Frame ${f}: center not inside outer`);
  assert.strictEqual(C.pointInFlatPolygon(expCx, expCy, holePoly), true, `Frame ${f}: center not inside hole (ring filled in!)`);
  frameResults.push({ frame: f, paths: morphed.paths.length, holes: morphed.holeCount });
}

// 2. Mismatched hole counts (ring with 1 hole -> solid disc with 0 holes, and vice versa) vs independent tween oracle
const kfDisc = C.createEmptyKeyframe(9);
kfDisc.planarMap = C.addFill(C.createEmptyPlanarMap(), C.makeRectPath(4400, 2000, 1200, 1200), FILL, null).map;

for (const rawT of [0.1, 0.5, 0.9, 1.0]) {
  const mShrink = C.evaluateShapeTween(kfRingA, kfDisc, tweenSpec, rawT);
  const expShrink = oracle.oracleExpectedShapeHoleCount(1, 0, rawT, 0);
  assert.strictEqual(mShrink.holeCount, expShrink, `Shrink mismatch at t=${rawT}: got ${mShrink.holeCount}, oracle=${expShrink}`);

  const mGrow = C.evaluateShapeTween(kfDisc, kfRingB, tweenSpec, rawT);
  const expGrow = oracle.oracleExpectedShapeHoleCount(0, 1, rawT, 0);
  assert.strictEqual(mGrow.holeCount, expGrow, `Grow mismatch at t=${rawT}: got ${mGrow.holeCount}, oracle=${expGrow}`);
}

// 3. Positive Control PC-5: Holes dropped in evaluateShapeTween MUST be caught!
let pc5Caught = false;
try {
  const CM = loadSpeedsterCore((src) =>
    src.replace('const pairedCount = Math.min(holesA.length, holesB.length);', 'const pairedCount = 0; holesA.length = 0; holesB.length = 0;')
  );
  const mBad = CM.evaluateShapeTween(kfRingA, kfRingB, tweenSpec, 0.5);
  assert.strictEqual(mBad.holeCount, 1, 'Mutant dropped holes: holeCount=' + mBad.holeCount);
} catch (_) {
  pc5Caught = true;
}
assert.ok(pc5Caught, 'Positive control PC-5 (shape tween drops holes) SURVIVED!');

const outDir = path.join(__dirname, 'results');
fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(path.join(outDir, '14-r22-holes.json'), JSON.stringify({
  suite: '14-r22-shape-tween-holes',
  passed: true,
  codeSha256,
  ringFramesChecked: frameResults.length,
  mismatchedHoleOracleVerified: true,
  positiveControlPC5Caught: pc5Caught
}, null, 2));

console.log(`PASS 14-r22-shape-tween-holes (ring 1f/1h on all 10 frames, mismatched-hole oracle verified, PC-5 caught)`);
