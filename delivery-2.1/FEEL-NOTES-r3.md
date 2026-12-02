# Speedster round 2.1: feel notes (Kham, on the potato, 2026-12-02)

Kham's own words, recorded by Kehai, with nothing added. Round 2.1 was opened from GitHub Pages
(`delivery-2.1/speedster.html`) in the Claude desktop app's browser.

1. "Feels snappy! Select box works! How do I set tween or whaever?"
2. With the tween set to **motion** on frame 1 and the blob moved on frame 10: "Just jumps, no slide"

### What Kehai saw (not Kham's words)
The screenshot showed the span 1–9 with Type = **motion**, Ease, Rotate and Orient to Path shown, and the blob as a
raw brush shape.
- Flash-style motion tweens move symbols and objects, not raw shapes, so a raw shape jumps at the keyframe.
- The Inspector offers "motion" anyway, with no warning that it won't apply here.
3. After switching to **Shape**: "OH! It moves! It also fills in while moving lmao"

### Kehai's reading (not Kham's words)
The blob is a brush ring: one face with one hole. The in-between frames fill the hole and become a solid disc.
The shape-tween code builds its contour from the face's outer boundary only. Round 2's page source shows
`extractContourPoints` taking "the first filled face" outline, which leaves holes out. So shape tweens drop
holes: a ring morphs as a disc, then snaps back to a ring on the last keyframe.
4. "Clear works! New works *and* pops up a warning so you don't lose unsaved progress! Eraser works! Didn't try restore tho"
