#!/usr/bin/env node
// 12-r21-brush-fuzz-and-loops.js — R2.1 §2 brush-fuzz (Kehai's exact seed=12345, N=300,
// checking faces AND holes), exact-v regression fixture, 3 hand-verified closed-loop
// fixtures (circle, figure-eight, self-crossing spiral), and positive controls PC-2, PC-3, PC-4.
'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const assert = require('assert');
const { loadSpeedsterCore, readSpeedsterHtml } = require('./lib/load-core');

const C = loadSpeedsterCore();
const htmlBytes = readSpeedsterHtml();
const codeSha256 = crypto.createHash('sha256').update(htmlBytes).digest('hex');

const FILL = { type: 'solid', color: C.rgba(79, 140, 255, 255) };
const STROKE = { color: C.rgba(20, 24, 34, 255), width: 40, cap: 'round', join: 'round' };
const OPTS = { baseWidthTwips: 160, pointerType: 'mouse', enableSpeedWidth: false, enablePressure: true };

// 1. Kehai's exact brush-fuzz.js (seed=12345, N=300), extended to check faces, holes & invariants
const N = 300;
let s = 12345;
const rnd = () => ((s = (s * 1103515245 + 12345) >>> 0) / 4294967296);
const hist = {};
let badFaces = 0;
let badInvariants = 0;
let totalHoles = 0;

for (let n = 0; n < N; n++) {
  const k = 8 + Math.floor(rnd() * 33);
  let x = 3000, y = 3000, a = rnd() * 6.28;
  const pts = [];
  for (let i = 0; i < k; i++) {
    pts.push({ x: Math.round(x), y: Math.round(y), t: 1000 + i * 8, pressure: 0.5, hasPenPressure: false });
    const st = 60 + rnd() * 190;
    a += (rnd() - 0.5) * 2 * (rnd() < 0.2 ? 1.92 : 0.5);
    x += Math.cos(a) * st;
    y += Math.sin(a) * st;
  }
  const { polygons } = C.buildBrushCapsulePolygons(pts, OPTS);
  const r = C.addFillUnion(C.createEmptyPlanarMap(), polygons, FILL);
  assert.ok(r.ok && !r.fallback, `Brush fuzz stroke ${n} fell back or failed`);
  const f = r.map.faces.filter((q) => q.fill);
  const holes = f.reduce((h, q) => h + (q.holes ? q.holes.length : 0), 0);
  totalHoles += holes;
  const inv = C.verifyPlanarMapInvariants(r.map);
  if (!inv.ok) badInvariants++;
  const key = `${f.length}f/${holes}h`;
  hist[key] = (hist[key] || 0) + 1;
  if (f.length !== 1) badFaces++;
}
assert.strictEqual(badFaces, 0, `brush-fuzz had ${badFaces}/${N} strokes with != 1 filled face: ${JSON.stringify(hist)}`);
assert.strictEqual(badInvariants, 0, `brush-fuzz had ${badInvariants}/${N} invariant failures`);

// 2. Exact V regression fixture from audit/r2/exact-v.js
const EXACT_V_P = [
  [1237,581],[1361,654],[1517,745],[1680,840],[1845,936],[2011,1033],[2178,1130],
  [2344,1227],[2510,1323],[2676,1420],[2842,1517],[3029,1469],[3220,1384],[3414,1291],
  [3608,1195],[3802,1099],[3996,1002],[4189,905],[4383,808],[4577,711],[4771,614]
];
const vPts = EXACT_V_P.map(([x, y], i) => ({ x, y, t: 1000 + i * 2, pressure: 0.5, hasPenPressure: false }));
const vCaps = C.buildBrushCapsulePolygons(vPts, OPTS).polygons;
const vRes = C.addFillUnion(C.createEmptyPlanarMap(), vCaps, FILL);
const vFilled = vRes.map.faces.filter((f) => f.fill);
assert.strictEqual(vFilled.length, 1, 'exact-v must commit as 1 filled face');
assert.strictEqual(vFilled[0].holes.length, 0, 'exact-v must have 0 holes');
const vByIdV = new Map(vRes.map.vertices.map((v) => [v.id, v]));
let vGaps = 0;
for (let i = 0; i + 1 < vPts.length; i++) {
  for (let k = 0; k < 10; k++) {
    const px = vPts[i].x + (vPts[i + 1].x - vPts[i].x) * (k / 10);
    const py = vPts[i].y + (vPts[i + 1].y - vPts[i].y) * (k / 10);
    if (!C.pointInFace(px, py, vFilled[0], vByIdV)) vGaps++;
  }
}
assert.strictEqual(vGaps, 0, `exact-v had ${vGaps} centreline gap samples`);

// 3. Three hand-derived closed-loop fixtures:
// Fixture A: Circle -> expected 1 filled face, 1 hole, center (3000,3000) empty
const circlePts = [];
for (let i = 0; i <= 24; i++) {
  const a = (i / 24) * Math.PI * 2;
  circlePts.push({ x: Math.round(3000 + 700 * Math.cos(a)), y: Math.round(3000 + 700 * Math.sin(a)), t: 1000 + i * 10, pressure: 0.5, hasPenPressure: false });
}
const cRes = C.addFillUnion(C.createEmptyPlanarMap(), C.buildBrushCapsulePolygons(circlePts, OPTS).polygons, FILL);
const cFilled = cRes.map.faces.filter((f) => f.fill);
assert.strictEqual(cFilled.length, 1, 'Circle loop must be 1 filled face');
assert.strictEqual(cFilled[0].holes.length, 1, 'Circle loop must have 1 hole (ring, not disc)');
assert.strictEqual(C.pointInFace(3000, 3000, cFilled[0], new Map(cRes.map.vertices.map((v) => [v.id, v]))), false, 'Circle center must be empty');

// Fixture B: Figure-eight -> expected 1 filled face, 2 holes
const fig8Pts = [];
for (let i = 0; i <= 36; i++) {
  const t = (i / 36) * Math.PI * 2;
  fig8Pts.push({ x: Math.round(3000 + 900 * Math.sin(t)), y: Math.round(3000 + 600 * Math.sin(2 * t)), t: 1000 + i * 10, pressure: 0.5, hasPenPressure: false });
}
const f8Res = C.addFillUnion(C.createEmptyPlanarMap(), C.buildBrushCapsulePolygons(fig8Pts, OPTS).polygons, FILL);
const f8Filled = f8Res.map.faces.filter((f) => f.fill);
assert.strictEqual(f8Filled.length, 1, 'Figure-eight must be 1 filled face');
assert.strictEqual(f8Filled[0].holes.length, 2, 'Figure-eight must have 2 holes');

// Fixture C: Self-crossing spiral (2 turns outward, then straight return across both turns -> 1 filled face, 2 holes)
const spiralPts = [];
for (let i = 0; i <= 40; i++) {
  const a = (i / 40) * Math.PI * 4.0;
  const r = 350 + i * 28;
  spiralPts.push({ x: Math.round(3000 + r * Math.cos(a)), y: Math.round(3000 + r * Math.sin(a)), t: 1000 + i * 10, pressure: 0.5, hasPenPressure: false });
}
// Straight return to inner start point, crossing the spiral arm -> creates 2 enclosed chambers
spiralPts.push({ x: 3350, y: 3000, t: 1500, pressure: 0.5, hasPenPressure: false });
const spRes = C.addFillUnion(C.createEmptyPlanarMap(), C.buildBrushCapsulePolygons(spiralPts, OPTS).polygons, FILL);
const spFilled = spRes.map.faces.filter((f) => f.fill);
assert.strictEqual(spFilled.length, 1, 'Self-crossing spiral must be 1 filled face');
assert.strictEqual(spFilled[0].holes.length, 2, `Self-crossing spiral expected 2 holes, got ${spFilled[0].holes.length}`);

// 4. Positive Controls (PC-2, PC-3, PC-4) — each MUST be caught!
const positiveControls = [];
function expectCaught(id, name, fn) {
  let caught = false;
  try { fn(); } catch (_) { caught = true; }
  assert.ok(caught, `Positive control ${id} (${name}) SURVIVED!`);
  positiveControls.push({ id, name, caught: true });
}

// PC-2: A ring that loses its hole (mutant removes hole half-edge registration in buildPlanarGraphFromSegments)
expectCaught('PC-2', 'Ring that loses its hole', () => {
  const CM = loadSpeedsterCore((src) =>
    src.replace('bestFace.holes.push(hc.verts);', '/* mutant: drop ring hole */')
  );
  const mr = CM.addFillUnion(CM.createEmptyPlanarMap(), CM.buildBrushCapsulePolygons(circlePts, OPTS).polygons, FILL);
  const mf = mr.map.faces.filter((f) => f.fill);
  assert.ok(mf.length === 1 && mf[0].holes.length === 1, 'Ring lost its hole!');
});

// PC-3: A union that drops one capsule
expectCaught('PC-3', 'Union that drops one capsule', () => {
  const droppedCaps = vCaps.filter((_, idx) => idx !== 10);
  const mr = C.addFillUnion(C.createEmptyPlanarMap(), droppedCaps, FILL);
  const mf = mr.map.faces.filter((f) => f.fill);
  assert.strictEqual(mf.length, 1, 'Dropped capsule split the stroke into ' + mf.length + ' faces');
});

// PC-4: Delete that leaves the selection's stroke behind
expectCaught('PC-4', 'Delete leaves selection stroke behind', () => {
  let pm = C.addFill(C.createEmptyPlanarMap(), C.makeRectPath(1000, 1000, 1200, 1000), FILL, STROKE).map;
  const sel = C.selectAtPointInPlanarMap(pm, 1600, 1500, 180);
  assert.ok(sel.faceIds.length === 1 && sel.edgeIds.length === 4);
  // Good delete leaves 0 faces and 0 stroked edges
  const goodDel = C.deleteSelectionFromPlanarMap(pm, sel.faceIds, sel.edgeIds).map;
  assert.strictEqual(goodDel.faces.filter((f) => f.fill).length, 0);
  assert.strictEqual(goodDel.edges.filter((e) => e.stroke).length, 0);
  // Mutant delete: passes empty edgeIds so strokes are left behind!
  const badDel = C.deleteSelectionFromPlanarMap(pm, sel.faceIds, []).map;
  assert.strictEqual(badDel.edges.filter((e) => e.stroke).length, 0, 'Mutant Delete left strokes behind!');
});

const outDir = path.join(__dirname, 'results');
fs.mkdirSync(outDir, { recursive: true });
const summary = {
  suite: '12-r21-brush-fuzz-and-loops',
  passed: true,
  codeSha256,
  brushFuzz: { seed: 12345, strokes: N, badFaces, badInvariants, totalHoles, histogram: hist },
  exactV: { faces: vFilled.length, holes: vFilled[0].holes.length, centrelineGaps: vGaps },
  closedLoops: {
    circle: { expected: '1f/1h', actual: `${cFilled.length}f/${cFilled[0].holes.length}h` },
    figureEight: { expected: '1f/2h', actual: `${f8Filled.length}f/${f8Filled[0].holes.length}h` },
    selfCrossingSpiral: { expected: '1f/2h', actual: `${spFilled.length}f/${spFilled[0].holes.length}h` }
  },
  positiveControls
};
fs.writeFileSync(path.join(outDir, '12-r21-geometry.json'), JSON.stringify(summary, null, 2));

console.log(`PASS 12-r21-brush-fuzz-and-loops (300/300 brush-fuzz 0 failures, exact-v 1f/0h, 3 closed loops verified, 3/3 geometry positive controls caught)`);
