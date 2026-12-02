# Speedster round 2: feel notes (Kham, on the potato, 2026-12-02)

The judged half of the round. Kham's own words, recorded by Kehai, with nothing added. Round 2 was opened from the
studio's Neocities copy (`/a/speedster/delivery-2/speedster.html`) in the Claude desktop app's browser, with Kehai
watching through screenshots and reading the page. Input: the laptop's capacitive touchscreen with a rubber-tip
stylus, and touch.

## Kham's words
1. "lots of breaks a circles/loops drawn with brush auto fill in, is that meant to happen?"
2. "I haven't found a delete option for anything, or clear, or anything like that, so I assume I'm missing it"
3. "there is *huge* lag between the stroke and it actually happening, like for instance I tried erasing the whole
   screen like a full minute ago and it's still processing, was trying to clear it to test the stabiliser and pen
   pressure thing"
4. "Wouldn't refresh so I closed and reopened"
5. Stabiliser: "it makes the lines all silky smooth ;3 I can notice a difference in line quality, the lag is there the
   same regardless of its setting, so its cause lies outside of the stabiliser I think?"
6. Pen pressure with the stylus: "Tried a bunch, no discernable difference on my end"
7. "That's actually why I was trying to erase the screen in the first place, to draw something small to animate,
   which is how I discovered it froze if you tried to erase big and there was no clear or delete"
8. After the walkthrough's step 3: "No animation". Asked how he added the keyframe: "Pressed f6". Then, with the +Key
   button: "Oh! Ok it's sort of doing a thing! Still no idea what you mean when you say move or change the drawing but
   I just kept adding bits and it did bits so that's a thing"
9. With SEL: "sel did *something*, it made straight lines I could stretch with a filled shape out the middle"

## What Kehai checked in the page while Kham drew (not Kham's words)
- **No delete or clear exists.** The page's keydown handler has no Delete or Backspace action. There's no clear
  frame, clear stage or New. The only removals are Undo, the eraser, and "delete unused" in the Library.
- **The freeze was total.** During the big eraser stroke, the page didn't answer a screenshot request within 30 s: the
  main thread was blocked.
- **Reopening restores the old drawing with no choice.** The status bar said "Restored autosaved document from
  IndexedDB", and the toolbar has no New.
- **Pressure isn't the app's fault on this screen.** A pointer listener on the page saw every event as
  `pointerType: "touch"`, `pressure: 0.5` and contact `50×50`, all fixed. Only **8** move events arrived across
  several strokes, which fits the main thread being busy and missing input.
- **The second keyframe was never made with F6.** The timeline showed keyframes only at 1 and 21, and the layer
  extended to frame 33. F6 is a browser shortcut (it moves focus to the address bar), so the key never reached the
  page. The +Key button worked.
- **SEL can only reshape.** In `select` mode the only action is `hitTestDirectShape` → a direct-shape drag of a vertex
  or edge. There's no marquee, no selecting a whole shape and no move/translate code, so the walkthrough's "move the
  drawing" can't be done.
- **Tween type defaults to "none".**
