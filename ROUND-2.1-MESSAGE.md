# Speedster round 2.1: make it feel instant, keep strokes whole, and give it the basics

ConsciousNode SoftWorks. Same rules as rounds 1 and 2: Xinu (one file, zero dependencies, offline), clean-room,
inline and label every lift. Message by Kehai Interim, for Kham, after the round 2 audit and Kham's feel pass.

Thank you for round 2. These all hold, and must keep holding:
- the walkthrough;
- the gentle mouse default;
- curves that survive the merge;
- the measurement hygiene.

Round 2 isn't accepted yet for two reasons. The audit found a geometry bug (attached). Then Kham's feel pass on his
real laptop found that the app is **too slow to draw with** and is **missing basic editing**. Read
`feel/FEEL-NOTES-r2.md` first: it's his words, plus what we checked in the page while he drew.

**Priority order.** Do these in order. If you run out of room, deliver the finished ones working and tested, and say
which are missing.

## 1. It must feel instant (Kham's notes 3, 4, 5, 7)
On the potato, every stroke lags visibly after the pen lifts. One whole-screen eraser stroke froze the page for
**over a minute**: it didn't repaint, didn't take input, and couldn't even be refreshed, so Kham had to close the tab.
The stabiliser setting makes no difference to the lag, so it comes from committing the stroke into the planar map,
not from input smoothing.

Our page listener also saw only **8 pointer events across several strokes**. While the main thread is busy, the
user's hand isn't being heard at all.

- **Never block the main thread long.**
  - Show the stroke immediately, as a live preview, while the commit (union, cutting, merging) runs.
  - Run the commit in a Worker, or in slices that yield to the event loop. Your choice; say which.
  - Pointer input, repainting and the UI stay responsive during any commit, however big.
- **Commit only what's touched.** A stroke or eraser pass should only rework the part of the map its bounding box
  touches, not the whole map.
- **A commit that would take more than about 1 s** shows progress and can be cancelled (cancel = the stroke never
  happened, cleanly undone).
- **Measure it, on a slow machine profile** (CPU throttling ×6 in Chromium). Report median and worst commit time for:
  - a single stroke on an empty stage;
  - a single stroke on a stage holding 200 strokes;
  - an eraser pass across the whole stage holding 200 strokes;
  - pointer events received per second while a big commit runs.

  Put them in `results.jsonl`, measured, with no targets claimed that weren't measured.

## 2. Strokes stay whole, and loops stay rings (audit §1, Kham's note 1)
- **One continuous stroke commits as one connected region.** The audit's seeded fuzz (`audit/r2/brush-fuzz.js`, 300
  ordinary mouse strokes) found **115 (38%) split into several faces**. The exact V that splits is in
  `audit/r2/exact-v.js`, and the corner geometry is lost in snap-rounding or `cleanupAndMergePlanarMap`.
- **A closed loop drawn with the brush is a ring, not a disc.** Kham drew circles and they filled in. In Flash, a brush
  loop leaves its inside empty, and only the paint bucket fills it. A loop stroke commits as **one face with one
  hole**.
- **Delivered tests, at 0 failures:**
  - `brush-fuzz.js` with the audit's seed, extended to check holes as well as faces;
  - the V from `exact-v.js` as a fixture;
  - three closed-loop fixtures (a circle, a figure-eight and a spiral that crosses itself), each with its expected
    faces and holes written by hand.

  A brush stroke that becomes two faces, or a ring that loses its hole, is an **invariant failure**, not an honest
  fallback.

## 3. The basics an animator reaches for first (Kham's notes 2, 7, 8, 9)
**The story,** from Kham's first five minutes:
1. He scribbled to try the brush, then wanted a clean page to animate something small.
2. There's no clear, no delete and no New.
3. Erasing by hand froze the page, and it wouldn't refresh.
4. Reopening it, autosave put the scribble straight back.

His first animation attempt failed because F6 never reached the page. Then "move the drawing" couldn't be done,
because SEL only reshapes.

- **Selection and move.** Flash's arrow does three things, and Speedster has only the third:
  1. click a fill or stroke to select it;
  2. drag a box around things to select them;
  3. drag an edge or corner to reshape it.

  Add 1 and 2, plus moving a selection by dragging inside it or with the arrow keys. Show the selection plainly.
  Merge-drawing rules apply when the selection is dropped: say how.
- **Delete.** The Delete and Backspace keys, and a button, delete the selection.
- **Clear.** Clear the current keyframe, as one undoable step.
- **New and Open.**
  - A New document, with a confirm if there are unsaved changes.
  - On reopening, autosave **offers** to restore ("Restore your last drawing?") instead of doing it silently.
- **Keys the browser doesn't take.** F5, F6 and F7 can't be relied on in a browser: F6 moves focus to the address
  bar, so Kham's keyframe never happened. Keep the F-keys as a bonus, but bind every timeline action to keys that
  reach the page, and show those in the tooltips and the walkthrough. Also put "+Key" in the walkthrough text as the
  button to click.
- **Walkthrough step 3, for tweening:** say how to move the drawing (select it, drag it), and set the tween type in
  the step, so a newcomer actually gets a moving thing. Tween type still defaults to none for frame-by-frame. Say so
  in the walkthrough, because "adding bits on each frame" is a real way to animate too.

## 4. Pen pressure, honestly (Kham's note 6)
The laptop's screen sends `pointerType: "touch"`, with pressure fixed at 0.5 and contact size fixed at 50×50.
There's no pressure to read, so that's not a bug. But the Inspector shows "Pen Pressure: ON" anyway.

When the device reports no pressure, the toggle says so ("no pressure from this device"). Keep Mouse Speed-Width
offered for touch as well as for the mouse.

## Tests (each writes to `results.jsonl` with code and input hashes; every round 1 and 2 suite keeps passing)
1. **§1 timings** on the throttled profile. Also prove the main thread stays responsive: no task longer than 100 ms
   during a whole-stage eraser pass over 200 strokes, measured with the Long Tasks API in real Chromium.
2. **§2 fuzz and fixtures** at 0 failures, faces and holes both.
3. **Selection, move, delete, clear, New and the restore prompt**, end to end in a real browser with a real mouse.
   The walkthrough runs start to finish using **only** the keys and buttons it names, and ends with a moving
   (tweened) drawing.
4. **Positive controls (each must be caught):**
   - a commit that runs on the main thread in one piece (caught by test 1);
   - a ring that loses its hole;
   - a union that drops one capsule;
   - Delete that leaves the selection's stroke behind.

## Rules (unchanged)
"If a requirement can't be met, or conflicts with another, say so in REPORT.md and leave it failing. Never change
emulator or VM accessors, I/O, consoles, test harnesses, or the auditor's scripts to make a check pass. An emulator
must never read or write a guest's private memory."

"I can't" is an allowed answer. Ship an empty `FEEL-NOTES-r3.md` template, and don't fill it in: Kham does.

**Attached:** `audit/r2/` (`brush-fuzz.js`, `exact-v.js`, `why-unfilled.js`, `corner-gap.js`), `AUDIT-2.md`, and
`feel/FEEL-NOTES-r2.md`.
