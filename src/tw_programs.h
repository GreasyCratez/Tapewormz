// tw_programs.h - factory programs, shared by the plugin and the tests (plain data: no statics with destructors).
//
// SPDX-License-Identifier: MIT
#pragma once

#include "tw_params.h"

namespace twp {

struct KV { int p; float v; };
struct ProgDef { const char* name; int n; KV kv[10]; };

// Values are the parameters' plain values (Level dB, Face index 0..5, knobs 0..100, Diet 0..2, Bend 0/1).
constexpr ProgDef kPrograms[] = {
    { "Init", 0, {} },
    { "Sea Sick", 5, { { kFace, 0 }, { kAbuse, 62 }, { kSpeed, 30 }, { kAge, 35 }, { kCollar, 60 } } },
    { "Cassette In The Sun", 6, { { kFace, 0 }, { kAbuse, 48 }, { kSpeed, 55 }, { kAge, 55 }, { kSaturate, 40 }, { kCollar, 35 } } },
    { "Cheap Shimmer", 5, { { kFace, 1 }, { kAbuse, 55 }, { kSpeed, 45 }, { kAge, 40 }, { kCollar, 70 } } },
    { "Wire Tremor", 5, { { kFace, 1 }, { kAbuse, 85 }, { kSpeed, 80 }, { kSaturate, 30 }, { kCollar, 100 } } },
    { "Lifting Oxide", 5, { { kFace, 2 }, { kAbuse, 55 }, { kSpeed, 40 }, { kAge, 50 }, { kCollar, 30 } } },
    { "Heartbeat Gaps", 5, { { kFace, 2 }, { kAbuse, 70 }, { kSpeed, 60 }, { kAge, 25 }, { kCollar, 100 } } },
    { "Eaten Alive", 5, { { kFace, 3 }, { kAbuse, 65 }, { kSpeed, 45 }, { kAge, 45 }, { kCollar, 20 } } },
    { "Crinkle Garden", 5, { { kFace, 3 }, { kAbuse, 40 }, { kSpeed, 70 }, { kAge, 60 }, { kCollar, 85 } } },
    { "Slow Motor", 5, { { kFace, 4 }, { kAbuse, 60 }, { kSpeed, 35 }, { kAge, 35 }, { kCollar, 80 } } },
    { "Power Cut", 5, { { kFace, 4 }, { kAbuse, 95 }, { kSpeed, 50 }, { kSaturate, 35 }, { kCollar, 100 } } },
    { "Haunted Reel", 6, { { kFace, 5 }, { kAbuse, 60 }, { kSpeed, 50 }, { kAge, 50 }, { kSaturate, 30 }, { kCollar, 15 } } },
    { "Ritual Loop", 5, { { kFace, 5 }, { kAbuse, 45 }, { kSpeed, 40 }, { kAge, 40 }, { kCollar, 95 } } },
    { "Bent: Crawling Pitch", 8, { { kFace, 0 }, { kAbuse, 30 }, { kAge, 40 }, { kBend, 1 }, { kBSlither, 80 }, { kBSpool, 40 }, { kBSlime, 25 } } },
    { "Bent: Gutted Highs", 8, { { kFace, 2 }, { kAbuse, 45 }, { kBend, 1 }, { kBGnaw, 85 }, { kBDiet, 0 }, { kBSlime, 45 }, { kBBurrow, 30 } } },
    { "Bent: Hatching", 8, { { kFace, 3 }, { kAbuse, 35 }, { kAge, 45 }, { kBend, 1 }, { kBHatch, 80 }, { kBBurrow, 55 }, { kBDiet, 2 } } },
    { "Bent: Tape Echo", 7, { { kFace, 0 }, { kAbuse, 40 }, { kAge, 35 }, { kSaturate, 45 }, { kBend, 1 }, { kBSlither, 30 }, { kBPatch, 1 } } },
};
constexpr int kNumPrograms = (int)(sizeof(kPrograms) / sizeof(kPrograms[0]));

}  // namespace twp
