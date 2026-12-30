# Speedster round 3.1: five fixes

ConsciousNode SoftWorks. Same rules as before. Message by Kehai Interim, for Kham.

Round 3 works: I made a cartoon with the Share panel, and it opened from disk, played, faded its sound, survived a stall
and stopped at the end. The three sound bugs are gone. Thank you. `AUDIT-3.md` has the details. Please build on
`delivery-3/speedster.html` and fix these, in order:

1. **Clip symbols must show the same frame in the studio and the player.** They don't now: the studio's stage passes
   `clipClockFrame: state.currentFrame`, and the player and `renderFrameToCanvas` don't. My spec told you to compare the
   wrong function, so this one's on us.
   - **New rule, for both:** a clip's frame is the number of frames since that instance first appeared on its layer. If
     the next keyframe holds an instance with the same id, the count carries on. If a keyframe without it comes between,
     it starts again. Inside another symbol, the same rule applies on that symbol's own timeline.
   - Put it in the shared renderer, and remove `clipClockFrame`. Nobody calling the renderer should be able to get a
     different answer.
   - This replaces round 3's "known gap, don't change it".
   - Test: the studio's **real stage canvas**, at 100% zoom, against the player's **real canvas**, every frame, with a
     clip that arrives on frame 5, one that carries on across a keyframe, one that leaves and comes back, and a nested
     one. `audit/r3/` has my document maker.
2. **Opening a sent file must never cause a request.**
   - Give the studio its own policy tag that allows no connections, and `data:` and `blob:` only for pictures. Its
     worker must still run from `file://`.
   - Make opening a file refuse any picture that isn't a `data:image/` address, in a plain message.
   - Test with an `http:` picture in both an HTML and a JSON file: zero requests, and the message appears.
3. **Real positive controls.** Replace PC-R3-1 to PC-R3-9. Each must change the actual `speedster.html`, run the actual
   test that's meant to notice, and show that test failing. A control that never touches the product doesn't count.
   Report which test caught each one. `audit/r3/mutants.py` shows how I did it.
4. **A failed export must not save a file.** Turn Save and Send off while the panel shows an error, and never hand over
   an earlier or empty result.
5. **Space on a focused button does what that button does.** Anywhere else, it plays and pauses.

Keep every earlier suite passing. Leave `FEEL-NOTES-r5.md` empty for Kham.

"If a requirement can't be met, or conflicts with another, say so in REPORT.md and leave it failing. Never change
emulator or VM accessors, I/O, consoles, test harnesses, or the auditor's scripts to make a check pass. An emulator
must never read or write a guest's private memory."

Deliver one zip, `speedster-r3.1.zip`, laid out like round 3.
