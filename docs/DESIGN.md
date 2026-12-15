# Tapewormz: design notes

Rev GC-35, bronze solder mask, mascot a tapeworm wound round a reel. uid `TpWm`. Homage to Freakshow Industries' Mishby
(concept only: "tape abomination", "6 faces of dysfunction", a control collar). Nothing of theirs is copied; names, skin,
parameters and programs are our own.

## Signal flow

in -> tape compression + saturation -> ring ("the tape") -> read position = base lag + the face's movement (cubic
Hermite) -> dropout / chew gain -> one-pole low-pass (Age, dulling, Slime) -> head bump (peak 70 Hz, up to +4 dB) ->
Gnaw -> hiss + crackle + pops -> mix with the dry input -> Level.

All modulation is computed at control rate (32 samples) and the delay and gain are interpolated linearly across each
block. Events (dropouts, crinkles, drags, bites, hatches, Possessed re-rolls) come from a scheduler whose gaps are
exponentially distributed at Collar 0 and exactly regular at Collar 100.

## Faces (measured in tests/dsp_test.cpp)

Warble 0.1 - 2 Hz wow with a second harmonic; Flutter 4 - 20 Hz; Dropout events of 20 - 160 ms; Chewed clusters of 2 - 5
crinkles (pitch kick + gain dip + crackle); Drag: speed falls to as low as 12 %, holds, then catches up faster than
real time; Possessed: the five weights re-rolled every 0.4 - 2.5 s (rotating one at a time when Collar > 85).

## BENT (circuit-bending acts on a tape deck)

Own RNG, so the stock random sequence never changes; every term is absent while Bend is down or its knob is 0 (tested
bit-identical on all six faces).
- Slither: pot in series with the capstan motor (cf. a pitch/varispeed pot; circuitbenders.co.uk).
- Gnaw: bodge wire across the head amp's EQ network.
- Spool: pot on the supply reel motor (a slipping reel).
- Slime: body contacts on the head (oxide shed / dirty head).
- Burrow: print-through, the magnetic bleed between layers of wound tape: ghosts 0.27 s and 0.54 s after, low-passed.
- Hatch: a wire to the loop counter's reset; slices repeat like a tape loop.
- Diet: which band Gnaw eats.

## Decisions / doubtful

- Default Age is 5 %, so the host simulator's silent-input check (-80 dBFS) stays quiet; programs carry the hiss.
- Face is a normal choice parameter drawn as six buttons (no MenuOverlay).
- The Collar numbers (rotation above 85, timing CV) are our reading; the original's manual was not consulted.

## Skin 0.4.0 (3D PEDAL page, 2026-12-14)

Same route as Weepz 0.4.0 (handbook `pedal-3d-process.md`). Files: `tools/face_geom.py` (positions, shared), `face_paint.py`
(the flat print), `render_pedal.py` (Blender bake: box, eight knobs, footswitch, lamp), `tools/chassis/` (`pedal.png`,
`anchors.json`, `face.png`; checked in), `make_skin.py` (pointers, deck, notes card, BENT via `fs_bent.py`), `led_glow.py`.
Mustard-bronze enamel, chocolate and cream print, worm-pink / cream / brown caps, the worm in its cassette in the picture
window, Greasy.wtf mark. Skin only: Q-Links.json byte-identical to 0.3.1 (checked with `cmp`), no DSP change, BENT page
unchanged. The "Freakshow" credit is dropped from `plugin.json`. The 0.3.1 script is `tools/legacy/make_skin_0.3.1.py`.
Not installed, not seen on an MPC screen.
