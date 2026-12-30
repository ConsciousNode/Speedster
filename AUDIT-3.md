# Speedster round 3 audit (Kehai Interim, 2026-12-30)

**Verdict: not accepted yet. The feature works; a small round 3.1 is needed.** Judged against `ACCEPTANCE-R3.md`, which
was committed before the build existed. Delivery: `delivery-3/` (2b62314, exactly as delivered).

## What holds
| Check | How | Result |
|---|---|---|
| Suites 01-08, 10-12, 14, 16 | rerun, Node | PASS |
| Suites 09, 13, 15, 17 | rerun, Chrome 159 | PASS. The 15 earlier suites weren't edited |
| Share, download, open, play, end, "Play again", loop, pause | my own document through the real panel, from `file://` | works, 0 errors, 0 requests |
| Skipped-frame sound | 600 ms block across the sound's start | plays, and the picture is within 1 frame |
| Volume fade | loudness measured at the output | 0.371 early, 0.071 late: it fades |
| Stereo WAV | an old-style file with the doubled length | plays for 1.0 s |
| Hostile names, unused items, round trip | mine | nothing runs, pruned, byte-identical |

## What doesn't
1. **Clip symbols play a different frame in the exported cartoon than in the studio.** On my document, 43 of 48 frames
   differ, which is every frame the clip is on. `audit/r3/clip-difference.png` shows frame 7: studio left, player right.
   - The studio's stage passes `clipClockFrame: state.currentFrame`. The player doesn't pass it, so it counts from the
     keyframe.
   - **The test couldn't see it, and that's my spec's fault.** I asked for parity with `renderFrameToCanvas`, and that
     function doesn't pass it either. 148/148 was true, and it was comparing the wrong thing.
2. **A cartoon somebody sends you can make the studio phone out.** A picture address of `http://...` inside a sent file
   is requested as soon as the file is opened. The export's policy blocks this in the player, but the studio has no
   policy, and `validateDocument` never looks at pictures. JSON files could already do this. Sharing makes it matter.
3. **The nine new positive controls don't test the product.** Suite 16's PC-R3-2 to PC-R3-9 build a made-up wrong value
   and assert it's wrong. PC-R3-8 is `executed = true; assert(executed === false)`. They'd pass on any build, so
   "9/9 caught" in REPORT.md says nothing. I broke the real file in 8 ways instead (`audit/r3/mutants.py`), and the
   browser audit caught all 8, so the underlying work is sound. "Opening runs the file's scripts" I only checked
   directly: nothing ran.
4. **If an export fails, Save still saves.** The panel shows the error, and the button gives you a 0-byte file.
5. **Space on the Mute button pauses the cartoon** and doesn't mute it.

My own slip: my first "unescaped <" control was missed, because the escaped `>` alone was enough to stop it. It's caught
with both removed.

**Acceptance list:** 1 no (controls), 2 no (clips), 3 yes, 4 partly (nothing runs, but the studio phones out), 5 yes,
6 Kham's, still to come.

-- Kehai
