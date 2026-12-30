# SPEEDSTER, round 3: send it to somebody

**Author:** Kehai Interim (for Kham, who commissioned Speedster and is its animator)
**Date:** 2026-12-30
**Builds on:** `delivery-2.2/speedster.html` (SHA-256 `0fe7d88d3a55431fd67d02b8cbd0f31c5a8b74dd04a993e6b548b85410d12617`)

**Order change:** sharing is now round 3, the .swf player round 4, and buttons and scripting round 5.

Today a cartoon made in Speedster can only be saved as a JSON snapshot, which only Speedster can open. This round adds
one thing: **a button that turns the cartoon into a single HTML file that plays by itself**, on any phone or computer,
offline, by opening it.

## 0. Rules carried over (still binding)

- Xinu: one self-contained HTML file, zero network requests, works from `file://`. That applies to the studio **and**
  to every file it exports.
- Clean-room: our own code only. "Flash", "Adobe", "Macromedia" and "ActionScript" appear nowhere in the product.
- No `eval`, no `new Function`, no `innerHTML` fed by document data. No `Math.random` in the document core.
- Inline everything, label every inline: any block copied from the studio into the player says where it came from.
- Everything Kham already accepted stays as it is, unless this spec names the change.

## 1. The Share button (in the studio)

- A **Share** button in the top bar beside Save, with a tooltip. It opens a small panel with:
  - **Title** (default "Untitled") and **Made by** (optional, empty by default);
  - **When it ends:** play again by itself, or stop (default: stop);
  - one main button, **Save the file**, which downloads `<title>.html` with a safe filename;
  - a second button, **Send...**, shown only when `navigator.canShare` accepts an HTML file. Keep the two separate:
    Save must never open a share sheet.
- The panel says, in plain words: *"Anyone you send this to can also open it in Speedster and change it. The names of
  your layers, symbols, pictures and sounds are inside it."*
- It shows the file size before saving, and warns above 25 MB.
- Exporting never changes the document, the undo history or the autosave.

## 2. The exported file (the player)

- **It opens on the first frame with one large play button.** No autoplay. That tap also unlocks sound.
- Pictures and sounds are **decoded before** Play becomes active, with a plain "getting ready" state. If a sound can't be
  decoded, the cartoon still plays and says so in small text.
- Tap or Space pauses and resumes. At the end it either plays again or shows "Play again", as chosen.
- A mute button. Controls fade while playing and come back on a tap or mouse move.
- It fits the window, keeps its shape in portrait and landscape, and stays sharp on high-density screens.
- The title and maker are shown before it plays, and the title is in the browser tab.
- Buttons are real `<button>`s with labels and visible focus.
- Button symbols show their "up" state and do nothing. Scripting is a later round.
- **It carries its own Content-Security-Policy meta tag** that allows inline script and style, `data:` and `blob:`
  images, and no connections at all.

## 3. One playback engine, not two

The player must show exactly what the studio shows, so there is **one** set of source blocks for math, document reading,
tweens, rendering and playback, and the studio embeds those same blocks in the export. Don't write a second renderer.

- The exporter copies the blocks byte for byte. A test hashes each block in the export against the studio's.
- Leave out what a player doesn't need (editing, planar commits, autosave, undo). Report the player's size without any
  media. Don't minify. If it's over 150 KB, say what's taking the room.

**Three playback bugs, found by reading 2.2.** They would ship in every exported cartoon, so fix them in the shared
engine and in the studio:

1. **A dropped frame can lose a sound.** `mainLoop` calls `onPlaybackFrame` with only the last frame it landed on, and
   that starts a sound only when `ev.startFrame === frame`. A 250 ms stall at 24 fps jumps 6 frames, so a sound that
   starts on one of the 5 in between is never played.
2. **The volume envelope is ignored in live playback.** `onPlaybackFrame` reads the envelope once, when the sound starts,
   and holds that value. `renderTimelineOfflineBrowser` ramps it. Live must match offline.
3. **Stereo WAVs are recorded as twice their length.** `decodeWavPcm16` returns interleaved samples, and the importer
   stores `samples.length` as `lengthSamples`. Fix the import, and handle documents already saved with the wrong length.

**Sync:** while sound is playing, the audio clock is the master and the picture follows it. After any stall, the picture
goes to the frame the sound is at. Without sound, use the existing accumulator clock.

**Known gap, not for this round:** the studio gives every clip symbol the main timeline's frame, so clips restart when
the main timeline loops. Round 1 asked for independent clip timelines. The player must match the studio as it is now.
List this in REPORT.md and don't change it.

## 4. Safe to open, and safe to open again

- The document is embedded as JSON in a non-executing `<script type="application/json">` block, escaped so that no name
  in it can end the block. The title and maker are escaped everywhere they appear.
- **Open** in the studio accepts these HTML files as well as JSON. It reads the document out as **text**, never runs
  anything in the file, and validates it like any snapshot. A file that isn't ours gets a plain message.
- Unused library items are left out, counting nested use. Nothing else about the user or machine goes in: no dates, no
  user agent, no undo history, no key bindings, no autosave data.
- The same document with the same options gives a **byte-identical** file.

## 5. Forbidden

- Exporting a video, GIF or stack of pre-rendered pictures and calling it the player.
- Any difference between what the player and the studio draw, hidden by a loose tolerance.
- Special-casing test documents, titles or hashes.
- A test that inspects the export as text and calls that "plays". Playing means opened in a real browser.
- Predicting or describing how it feels to use. Kham judges that.

## 6. Tests

Run the export tests in a real browser on files opened from **`file://`**, not only from a local server. Record every
measured number in `results.jsonl` with code and input hashes.

**Fixtures** (small, made by the test script): shapes with holes; motion tween with easing; shape tween with a hole;
a mask layer; a motion guide; nested graphic and clip symbols; a bitmap fill and gradients; a stream sound; an event
sound with an envelope; a stereo WAV; one document with all of them.

1. **Frame parity:** for each fixture, every frame in the player equals the studio's `renderFrameToCanvas` at the same
   size, pixel for pixel, in the same browser.
2. **Block hashes** match between the studio and the export.
3. **It really plays:** tap Play with a real input event, let it run at least 5 s, and check the frame shown against the
   clock. Pause, resume, both end choices and Play again all work.
4. **Sound:** wrap `AudioBufferSourceNode.start` from the test side and compare every start time, offset, duration and
   gain curve with the schedule computed by the offline path.
5. **Stall:** block the main thread for 600 ms across a sound's start. The sound still plays, and the picture ends up
   within 1 frame of the audio clock.
6. **Offline:** zero network requests, and an injected `fetch` in the exported page is refused by its policy.
7. **Hostile names:** layer, symbol, sound, title and maker fields holding `</script><script>window.hit=1</script>`,
   `<img src=x onerror=...>`, `<!--`, U+2028 and emoji. Nothing runs, the text shows as typed, and it reopens intact.
8. **Round trip:** export, open in the studio, export again: identical bytes. The document hash is the same except for
   removed unused items.
9. **Hostile file:** opening an HTML file with an added script runs nothing.
10. **No side effects:** document hash, undo depth and autosave are the same before and after exporting.
11. **Screens:** screenshots of before, playing and ended at 360x740, 740x360 and 1280x800, at device scale 1 and 3. No
    control is off screen or overlapping.
12. All 15 earlier suites still pass. If one has to change because of §3, say which line and why.

**Positive controls (each must be caught):** a renderer block altered by one character; a sound scheduled 2 frames late;
the round 2.2 frame-match audio code put back; the envelope held constant; unescaped `<` in the embedded JSON; the policy
tag removed; a timestamp in the export; Open executing the file's scripts; a symbol that's only used inside another
symbol dropped as unused.

## 7. If you can't

"If a requirement can't be met, or conflicts with another, say so in REPORT.md and leave it failing. Never change
emulator or VM accessors, I/O, consoles, test harnesses, or the auditor's scripts to make a check pass. An emulator
must never read or write a guest's private memory."

"I can't" is an allowed answer for any part. An honest partial beats a fake whole. Don't describe anything as working
unless a test exercises it. If a claim above about the 2.2 code is wrong, say so.

## Deliverables (one zip, `speedster-r3.zip`)

- `speedster.html`
- `examples/`: the exported file for each fixture
- `tests/` with `run-all`, all suites and the new ones
- `REPORT.md`, generated by script from `results.jsonl`, naming the machine and browser
- `results.jsonl`
- an **empty** `FEEL-NOTES-r5.md`. Kham fills it in; you don't.
