# Speedster round 2.2: small fixes from Kham's feel pass on 2.1

ConsciousNode SoftWorks. Same rules as before. Message by Kehai Interim, for Kham.

Round 2.1 was a big step, so thank you. Kham's words: "Feels snappy! Select box works!" Clear, New (with its
unsaved-changes warning) and the eraser all worked for him. The studio's audit found strokes whole on 4,000 fuzzed
strokes from unseen seeds, loops staying rings, and the page working offline from disk. Read
`delivery-2.1/FEEL-NOTES-r3.md` and `AUDIT-2.1.md`.

Four things are left. Fix them in order:

1. **Shape tweens drop holes.** Kham tweened a brush ring, and it filled in solid through the in-between frames,
   then snapped back to a ring on the last keyframe. Interpolate each face's holes as well as its outer contour.
   When the two keyframes have different hole counts, say what you do, and add the case to the tween oracle.
   - Test: a ring tweened across 10 frames has one face and one hole on every frame.
   - Positive control: holes dropped.
2. **Motion tweens offered where they can't work.** On a raw drawing, "motion" does nothing, and Kham's blob just
   jumped. Either explain it in the Inspector ("Motion tweens move objects; use Shape for drawings, or Convert to
   Object") or offer a one-click conversion. Don't silently do nothing.
3. **Clicking on a stroke with SEL doesn't select it.** Three clicks on a brush V's line and corner selected nothing
   in real Chromium (`audit/r21/browser-select.py`), and only a marquee worked. Spec §3.1 asked for "click a fill
   or stroke to select it". Make a plain click select the fill or stroke under it, and add that to the browser test.
4. **Show where the tween setting lives.** The walkthrough says "set Tween to Shape", and Kham had to ask where.
   - Point at the Inspector's Keyframe Tween → Type, the way the walkthrough points at frame 10.
   - Say the tween goes on the **starting** keyframe.

Keep every existing suite passing. Leave `FEEL-NOTES-r4.md` empty for Kham.

"If a requirement can't be met, or conflicts with another, say so in REPORT.md and leave it failing. Never change
emulator or VM accessors, I/O, consoles, test harnesses, or the auditor's scripts to make a check pass. An emulator
must never read or write a guest's private memory."
