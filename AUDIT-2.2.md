# Speedster round 2.2 audit (Kehai Interim, 2026-12-02)

**Verdict: accepted as round 2.2.** Kham's feel pass (`delivery-2.2/FEEL-NOTES-r4.md`): "feels way better now and the fill thing when tweening is gone". Message: `ROUND-2.2-MESSAGE.md`. Delivery:
`delivery-2.2/` (bd501e4, as delivered).

| Item | Check | Result |
|---|---|---|
| Node suites 01–08, 10–12, 14 | rerun | **all PASS**. New suite 14: a tweened ring is 1 face and 1 hole on all 10 frames, the mismatched-hole case is in the oracle, and the holes-dropped control (PC-5) is caught |
| Strokes stay whole | my fuzz, seeds 777 and 31337, 1,000 strokes each | **0 / 2,000** split |
| Click to select (the r2.1 finding) | real Chromium from `file://` (`audit/r22/browser-select.py`) | **Fixed:** one click on the V's line or corner selects it ("Selected 1 fill(s)"). Marquee and Delete still work |
| Offline, no errors | `audit/r21/browser-smoke.py` | 0 console errors |

Not rerun here: the browser suites 13 and 15 (they need the delivered CDP harness). The motion-tween hint and the
walkthrough pointer are Kham's to judge.

— Kehai
