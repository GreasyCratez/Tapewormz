#!/usr/bin/env python3
"""Tapewormz skin (0.2.1, gothic Y2K futurism): the Freakshow wave's shared kit (tools/fs_y2k.py) fed this plugin's SPEC.

PEDAL  the pedal upright on the left (bronze translucent plastic, blue chrome rim, three lancet strips), the OUTBOARD window on the
       right (the six faces listed on its CRT). Q-Link columns, top to bottom:
         A  ABUSE, SPEED, ENGAGE (footswitch)
         B  FACE (six-step rotary), COLLAR
         C  AGE, SATURATE
         D  MIX, LEVEL                            (outboard window)
BENT   the circuit-bent board (tools/bent_board.py + tools/bent_spec.py), unchanged.

The 0.2.0 skin script is kept in tools/legacy/ for reference.
Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
"""
import fs_y2k

FACES = ["Warble", "Flutter", "Dropout", "Chewed", "Drag", "Possessed"]

SPEC = dict(
    product="Tapewormz",
    params=["Level", "Face", "Abuse", "Speed", "Age", "Saturate", "Collar", "Mix",
            "Slither", "Gnaw", "Spool", "Slime", "Burrow", "Hatch", "Diet", "Bend", "Engage"],
    choices={"Face": FACES, "Diet": ["Highs", "Lows", "Mids"]},
    bools=["Bend", "Engage"],
    paint=(74, 44, 16),                 # bronze
    accent=(255, 164, 48),              # amber
    mascot="worm",
    wordmark="Tapewormz",
    tagline="PARASITIC TAPE WRECK",
    rev="GC-35",
    face=[dict(knobs=["Abuse", "Speed"], foot="Engage"),
          dict(knobs=["Face", "Collar"]),
          dict(knobs=["Age", "Saturate"])],
    stepped={"Face": ["1", "2", "3", "4", "5", "6"]},
    labels={"Engage": "ENGAGE", "Saturate": "SATURATE"},
    outboard=dict(title="TAPEWORM.EXE",
                  display=dict(kind="list", title="Six Faces",
                               lines=["%d %s" % (i + 1, f.upper()) for i, f in enumerate(FACES)]),
                  columns=[dict(label="BLEND / OUT", items=["Mix", "Level"])],
                  notes=["COLLAR: LOW = WILD, HIGH = STEADY"]),
    status_l="GC-35 // CRATE-DUG FILTH",
    demo={"Face": (0.4, "Dropout"), "Engage": 1},
)

if __name__ == "__main__":
    fs_y2k.run(SPEC)
