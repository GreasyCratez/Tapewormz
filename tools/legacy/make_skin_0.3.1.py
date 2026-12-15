#!/usr/bin/env python3
"""Tapewormz skin (0.3.0, freak lab hardware): the Freakshow wave's shared kit (tools/fs_lab.py + tools/fs_art.py)
and its BENT page kit (tools/fs_bent.py), fed this plugin's SPEC.

PEDAL  the main unit on the left (beige box, mustard panel, the worm in the cassette in the picture window),
       the side module on the right (the six faces listed on its monitor, bar faders, the worm crawling out).
       Q-Link columns, top to bottom:
         A  ABUSE (hero dial), SPEED, ENGAGE (key)
         B  FACE (6-step rotary), COLLAR
         C  AGE, SATURATE
         D  MIX, LEVEL (side module, bar faders)
BENT   the mod bay (tools/fs_bent.py): the lid off, six bend knobs with label-maker notes, and the patch module.
       Q-Link columns, top to bottom:
         A  SLITHER, GNAW, SPOOL
         B  SLIME, BURROW, HATCH
         C  DIET (3-way slide switch), PATCH (the cable: NORM / ECHO / POST), BEND (the master, bottom right)

Older skin scripts are kept in tools/legacy/ for reference.
Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--screenshot <png>]
"""
import fs_lab

FACES = ["Warble", "Flutter", "Dropout", "Chewed", "Drag", "Possessed"]

SPEC = dict(
    product="Tapewormz",
    params=["Level", "Face", "Abuse", "Speed", "Age", "Saturate", "Collar", "Mix",
            "Slither", "Gnaw", "Spool", "Slime", "Burrow", "Hatch", "Diet", "Bend", "Engage", "Patch"],
    choices={"Face": FACES, "Diet": ["Highs", "Lows", "Mids"], "Patch": ["Norm", "Echo", "Post"]},
    bools=["Bend", "Engage"],
    theme=dict(body=(226, 214, 188), bezel=(62, 46, 36), panel=(248, 168, 58), ink_panel=(58, 32, 18), module=(114, 122, 98),
               hood=(40, 38, 32), lcd=(255, 190, 90), streaks=[(255, 150, 60), (255, 120, 170)], lamp=(255, 90, 40),
               icons="bolts",
               knobs=[((70, 48, 36), (236, 228, 206)), ((236, 228, 206), (70, 48, 36)), ((70, 48, 36), (236, 228, 206))],
               hero=((236, 228, 206), (160, 60, 40)), crt=(180, 240, 170),
               creature=("worm", [(244, 138, 160), (70, 44, 30)])),
    mascot="worm",
    wordmark="Tapewormz",
    tagline="PARASITIC TAPE WRECK",
    bent=dict(
        rev="GC-35",
        cols=[["Slither", "Gnaw", "Spool"], ["Slime", "Burrow", "Hatch"]],
        notes={"Slither": "WORM IN THE CAPSTAN", "Gnaw": "IT BITES", "Spool": "THE REEL SLIPS", "Slime": "DIRTY HEADS", "Burrow": "GHOSTS", "Hatch": "LOOP IT"},
        switch=dict(param="Diet", options=["HIGHS", "LOWS", "MIDS"], note="WHAT GNAW EATS"),
        patch=dict(param="Patch", options=["NORM", "ECHO", "POST"], jacks=[("PLAY", "REC"), ("SAT", "OUT")], note="SPLICE IT",
                   screens=[
                       dict(chain=["IN", "SAT", "TAPE", "HEAD", "OUT"], text=["STOCK", "WIRING"]),
                       dict(chain=["IN", "SAT", "TAPE", "HEAD", "OUT"], arcs=[("HEAD", "SAT", "FB", "hot")], text=["PLAY HEAD", "BACK INTO", "RECORD:", "TAPE ECHO"]),
                       dict(chain=["IN", "TAPE", "HEAD", "SAT*", "OUT"], text=["SATURATE", "AFTER THE", "TAPE"])]),
        bend="Bend", bend_note="FLIP IT", tank="FEED: TAPE ONLY"),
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
    fs_lab.run(SPEC)
