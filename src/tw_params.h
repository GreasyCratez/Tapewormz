// tw_params.h - Tapewormz parameter list (ORDER IS FROZEN once released: only ever append).
//
// SPDX-License-Identifier: MIT
//
// 0 Level, then the face (what you play), then the 8 BENT parameters last. Every knob holds a plain 0..100 value
// except Level (dB). Knob FX (MPC Sample): Abuse / Age / Mix, shift Speed / Saturate / Collar.
#pragma once

namespace twp {

enum P
{
    kLevel,                                         // output level, dB (parameter 0: the host nudges it on load)
    kFace,                                          // Warble, Flutter, Dropout, Chewed, Drag, Possessed
    kAbuse, kSpeed, kAge, kSaturate, kCollar, kMix, // the six knobs
    // BENT page (appended): circuit bends on the tape path, all inert while Bend is down
    kBSlither, kBGnaw, kBSpool, kBSlime, kBBurrow, kBHatch, kBDiet, kBend,
    kEngage,                                        // footswitch (appended in 0.2.0): Off = true bypass
    kBPatch,                                        // re-patch (appended): Norm, Echo, Post; acts only while Bend is up
    kNumParams
};

}  // namespace twp
