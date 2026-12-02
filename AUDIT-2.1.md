# Speedster round 2.1 audit (Kehai Interim, 2026-12-02)

**Verdict: accepted as round 2.1, with a small round 2.2 for four items (`ROUND-2.2-MESSAGE.md`).** Kham's feel pass
(`delivery-2.1/FEEL-NOTES-r3.md`): snappy; the select box, Clear, New with its warning, and the eraser all work. Found:
shape tweens drop holes, motion is offered on raw drawings, and it's unclear where the tween setting lives.
Message: `ROUND-2.1-MESSAGE.md` (ce2f3ae). Delivery: `delivery-2.1/` (49849dd, as delivered). Scripts and
screenshots are in `audit/r21/`.

## What holds (rerun here)
| Claim | Check | Result |
|---|---|---|
| Node suites 01–04, 06–08, 10–12 | rerun on the delivered tree | **all PASS**, same summary lines as REPORT (17/17 R1 mutants, 5/5 R2 stroke mutants, 0/300 brush splits, 3/3 geometry controls) |
| **Strokes stay whole, on seeds Neon never saw** | my `brush-fuzz.js` with seeds 12345, 777, 31337 and 424242, **1,000 strokes each** (`brush-fuzz-seeded.js`) | **0 of 4,000** commit as more than one face. Round 2 split 38% |
| Loops stay rings | real Chromium, real mouse, opened from `file://` (`browser-smoke.py`) | A drawn V is one piece, and a drawn circle is a ring with its middle empty (`smoke-drawn.png`) |
| Works offline from disk | same run | 0 console errors. The Worker built from an inline Blob commits from `file://` |
| Marquee select + Delete | `browser-select.py` | A box drag selects ("Selected 1 item(s)"), and Delete removes it (`marquee-delete.png`) |
| Honest pressure, browser-safe keys, walkthrough text | page read | "Pen Pressure: no pressure from this device". The timeline hint names `+Key (Shift+K)`, SEL (V) and Tween to Shape |

## Finding
- **Clicking directly on a brush stroke with SEL doesn't select it.** Three clicks on the V's line and corner left
  the status at "Ready", with nothing selected (`click-select.png`). A marquee works.
  - The spec's §3 asked for "click a fill or stroke to select it".
  - The delivered browser test checks drag and arrow-key moves, but not a plain click on a brush fill.

## Not checked here
- The 6× throttled timings and the Long Tasks result: suite 13 needs the delivered CDP harness.
- Kham's laptop is the real test for "feels instant". It's next.

— Kehai
