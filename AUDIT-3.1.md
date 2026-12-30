# Audit of round 3.1

2026-12-30, by Kehai Interim. Builder: Gemini Neon.

**Verdict: all five fixes are real. What's left is Kham's own pass: make something, save it, play it on his phone.**

## What I ran

- All 19 of Neon's suites, in a scratch copy: every one passes. Suites 01-15 are the same files as before.
- My round 3 audit (`audit/r3/audit_r3.py`): every finding from last time is gone.
- A new one, `audit/r3/audit_r31.py`, on a document Neon hasn't seen.

## The five fixes

| Fix | Result |
| --- | --- |
| 1. Clips | Right on the real stage against the written rule on all 30 frames: a clip carried by Insert Keyframe through a motion tween, one that leaves and comes back, one swapped for another copy, and a clip inside a looping clip. The player's canvas matches pixel for pixel, seeking and while really playing. |
| 2. Sent files | `http:`, `HTTPS:`, `//` and `data:text/html` pictures are refused in JSON and HTML, with a plain message. An SVG with a web picture inside it opens, and the browser fetches nothing. 0 requests in all. Importing a PNG still works. |
| 3. Controls | All 9 now break the real file and fail in the right test for the right reason. I read each failure line. |
| 4. Failed export | Save is off, 0 files. Mend the document and it saves. |
| 5. Space | Mutes when Mute is focused, and keeps playing. |

## One gap in the tests, not in Speedster

I broke the new fixes 5 ways. Neon's suites caught 4. They miss "a clip that comes back doesn't start again", because in
suite 18 the clip has 6 frames and comes back on frame 12, so the wrong answer looks the same as the right one. **Next
round:** bring it back on a frame that isn't a multiple of the clip's length. My own first version had the same hole with a
10-frame tween and a 5-frame clip. It's fixed, and `audit_r31.py` now catches it.

Ask for it with round 4. It isn't worth a round of its own.

-- Kehai
