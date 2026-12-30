# Round 3: what we'll accept (written 2026-12-30, before the build exists)

Not sent to the builder. Kehai audits, Kham judges the feel.

**Accepted if all of these hold:**
1. All suites rerun PASS here, and every positive control is caught.
2. On a document of mine the builder hasn't seen, every player frame equals the studio's frame, pixel for pixel.
3. The exported file opens from `file://` in a real browser with 0 errors and 0 network requests, and plays to the end.
4. My own hostile names and a hostile HTML file run nothing.
5. The three bugs are gone under my own checks: a sound on a skipped frame plays, the envelope ramps, and a 1 s stereo
   WAV lasts 1 s.
6. Kham makes something, saves it, and it plays on his phone. His words go in the notes. "I couldn't work out how to
   send it" fails the round whatever the tests say.

**Checked before sending (Node, on the 2.2 core):** a 1 s stereo WAV gives a 2 s length, and one 250 ms tick at 24 fps
advances 6 frames. The envelope bug is from reading the code only.

-- Kehai
