// tw_engine.h - the Tapewormz DSP: a tape machine with something living in it.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (per channel, stereo in / out):
//
//   in -> tape compression + saturation (SATURATE) -> record into a ring ("the tape")
//      -> play back from a read position that moves: base lag + the FACE's movement (see below)
//      -> x dropout / chew gain -> low-pass (AGE: highs wear off; the face can dull it too) -> head bump (AGE)
//      -> + hiss (AGE) + crackle (Chewed) -> mix with the dry input (MIX) -> x LEVEL
//
// FACE (one of six; Possessed runs all of them at random). ABUSE is how bad the face is, SPEED how fast it happens,
// COLLAR how restrained: 0 = timing, depth and rate wander at random, 100 = steady, regular and predictable.
//   Warble    slow wow: the read position drifts back and forth (0.1 - 2 Hz), pitch sways
//   Flutter   fast flutter (4 - 20 Hz), a shimmer with some jitter
//   Dropout   the oxide lifts: the level dips and darkens for 20 - 160 ms at a time
//   Chewed    the tape is eaten: clusters of crinkles, each a pitch blip, a dip and a crackle
//   Drag      the transport slows (the delay grows, pitch falls) and then spins back up
//   Possessed a random mixture of the five, re-rolled every 0.4 - 2.5 s
//
// The read position never sits further back than the face needs (a few samples when ABUSE is down, so the pedal is
// close to latency-free then). Nothing is allocated in process(): the rings are made in the constructor.
//
// BENT (circuit-bend) page: eight parameters gated by Bend. While Bend is down, or every bend knob is 0, the output is
// bit-identical to the stock machine. Bends use their own random generator, so the stock sequence never changes.
//   Slither  a worm crawls through the capstan: a slow pitch wave that travels from left to right
//   Gnaw     bites: a band (Diet) is eaten out of the sound in short bites
//   Spool    the reel slips: the speed random-walks, the pitch wanders and settles
//   Slime    oxide shed: the highs go and crackle pops start
//   Burrow   print-through: faint dull ghosts of the sound 0.27 s and 0.54 s later (no feedback)
//   Hatch    the tape loops back on itself: short slices repeat 2 - 6 times
//   Diet     what Gnaw eats: highs / lows / mids
//   Patch    re-routes the existing path (acts only while Bend is up; Norm = the sound above):
//              Echo  a play head is patched back into the record head: a tap 190 ms back in the ring is added to the
//                    record input at half gain (less at high Saturate, so the repeats always die away), in front of the tape
//                    compression / saturation
//              Post  the compression / saturation moves to after playback: the worm's damage, hiss and crackle get
//                    squashed too, and the record side is clean (needs Saturate > 0 to be heard)
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace tw {

constexpr float kPi = 3.14159265358979f;
constexpr int kRing = 131072;           // tape per channel (1.36 s at 96 kHz)
constexpr int kMask = kRing - 1;
constexpr int kCtl = 32;                // control-rate block (samples)

enum Face { kWarble, kFlutter, kDropout, kChewed, kDrag, kPossessed, kNumFaces };
constexpr const char* kFaceName[kNumFaces] = { "Warble", "Flutter", "Dropout", "Chewed", "Drag", "Possessed" };
constexpr int kNumReal = 5;             // the five real faces (Possessed mixes them)
enum Diet { kHighs, kLows, kMids };

inline float clamp01(float v) { return std::min(1.0f, std::max(0.0f, v)); }

struct Rng
{
    uint32_t s = 0x9E3779B9u;
    explicit Rng(uint32_t seed = 0x9E3779B9u) : s(seed ? seed : 1u) {}
    float next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (float)(s >> 8) * (1.0f / 8388608.0f) - 1.0f; }   // -1..1
    float uni() { return 0.5f * next() + 0.5f; }
};

// A slow random wander in -1..1: a new target every `period` control blocks, followed with a one-pole.
struct Wander
{
    float cur = 0.0f, tgt = 0.0f;
    int left = 0;
    float step(Rng& r, int period, float k)
    {
        if (--left <= 0) { left = period; tgt = r.next(); }
        cur += (tgt - cur) * k;
        return cur;
    }
};

inline float softClip(float x)          // tanh-like, bounded by 1 for |x| <= 3
{
    const float c = std::min(3.0f, std::max(-3.0f, x));
    return c * (27.0f + c * c) / (27.0f + 9.0f * c * c);
}

// Cubic Hermite read from a ring: `d` samples behind the newest sample (index w), d >= 3.
inline float readTape(const float* b, int w, float d)
{
    const int di = (int)d;
    const float f = 1.0f - (d - (float)di);                 // in (0, 1]
    const int i = w - di - 1;
    const float xm1 = b[(i - 1) & kMask], x0 = b[i & kMask], x1 = b[(i + 1) & kMask], x2 = b[(i + 2) & kMask];
    const float c1 = 0.5f * (x1 - xm1);
    const float c2 = xm1 - 2.5f * x0 + 2.0f * x1 - 0.5f * x2;
    const float c3 = 0.5f * (x2 - xm1) + 1.5f * (x0 - x1);
    return ((c3 * f + c2) * f + c1) * f + x0;
}

// The next gap between events: collar 1 = exactly `mean`, collar 0 = random (exponential, clipped).
inline float nextInterval(Rng& r, float mean, float collar)
{
    const float u = std::max(0.02f, r.uni());
    const float e = std::min(4.0f, -std::log(u));
    return mean * std::max(0.1f, e + (1.0f - e) * collar);
}

struct Settings
{
    float level = 0.0f;                 // dB
    int face = kWarble;
    float abuse = 50, speed = 40, age = 5, saturate = 25, collar = 50, mix = 100;   // 0..100
    bool bend = false;
    float slither = 0, gnaw = 0, spool = 0, slime = 0, burrow = 0, hatch = 0;        // 0..100
    int diet = kHighs;
    int bPatch = 0;                     // 0 Norm, 1 Echo, 2 Post (only while bend is on)
    bool engage = true;                 // footswitch: false = true bypass (dry), 5 ms ramp
};

struct Bq
{
    float b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
    float run(float x) { const float y = b0 * x + z1; z1 = b1 * x - a1 * y + z2; z2 = b2 * x - a2 * y; return y; }
    void peak(float f, float gdb, float q, float fs)
    {
        const float A = std::pow(10.0f, gdb / 40.0f), w = 2.0f * kPi * f / fs, al = std::sin(w) / (2.0f * q), c = std::cos(w);
        const float a0 = 1.0f + al / A;
        b0 = (1.0f + al * A) / a0; b1 = -2.0f * c / a0; b2 = (1.0f - al * A) / a0;
        a1 = -2.0f * c / a0; a2 = (1.0f - al / A) / a0;
    }
};

class Engine
{
public:
    Engine() : ringL_((size_t)kRing, 0.0f), ringR_((size_t)kRing, 0.0f) { reset(); }

    void prepare(float fs) { fs_ = fs > 8000.0f ? fs : 48000.0f; reset(); }

    void reset()
    {
        std::fill(ringL_.begin(), ringL_.end(), 0.0f);
        std::fill(ringR_.begin(), ringR_.end(), 0.0f);
        w_ = 0;
        rng_ = Rng(0x7A9E1u); brng_ = Rng(0xBEEF5u);
        wn_ = {}; wn2_ = {}; wn3_ = {}; wn4_ = {}; for (auto& x : bwn_) x = {};
        for (int i = 0; i < kNumReal; ++i) { wt_[i] = 0.0f; wgt_[i] = 0.0f; }
        wt_[0] = 1.0f; wgt_[0] = 1.0f;
        ph1_ = ph2_ = phf_ = 0.0f;
        dropTimer_ = 1.0f; dropLeft_ = 0.0f; dropG_ = 1.0f;
        chewTimer_ = 1.5f; chewBurst_ = 0; chewGap_ = 0.0f; chewOff_ = 0.0f; chewG_ = 1.0f; crackle_ = 0.0f;
        dragPhase_ = 0; dragTimer_ = 3.0f; dragV_ = 1.0f; dragVt_ = 1.0f; dragX_ = 0.0f; dragHold_ = 0.0f;
        posTimer_ = 1.0f; posIdx_ = 0;
        phS_ = 0.0f; spoolX_ = 0.0f; spoolP_ = 0.0f;
        biteTimer_ = 1.0f; biteLeft_ = 0.0f; bite_ = 0.0f; popTimer_ = 0.5f; popEnv_ = 0.0f;
        hatchTimer_ = 1.0f; hatchPhase_ = 0.0f; hatchSlice_ = 0.06f; hatchOff_ = 0.0f; hatchN_ = 0; hatchG_ = 1.0f;
        dL_ = dR_ = 64.0f; dtL_ = dtR_ = 64.0f;
        eng_ = 1.0f; engT_ = 1.0f;
        gain_ = 1.0f; gainT_ = 1.0f; alpha_ = 1.0f; alphaT_ = 1.0f;
        lpL_ = lpR_ = 0.0f; gLpL_ = gLpR_ = 0.0f; envL_ = envR_ = 0.0f;
        lowAL_ = lowAR_ = lowBL_ = lowBR_ = 0.0f; hpL_ = hpR_ = 0.0f;
        envPL_ = envPR_ = 0.0f; patch_ = 0; echoD_ = 0.19f * fs_;
        hissL_ = hissR_ = 0.0f; bumpL_ = Bq(); bumpR_ = Bq(); bumpAge_ = -1.0f;
    }

    void set(const Settings& s) { s_ = s; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        float* rl = ringL_.data();
        float* rr = ringR_.data();
        int pos = 0;
        while (pos < n)
        {
            const int m = std::min(kCtl, n - pos);
            control((float)m / fs_);
            const float inv = 1.0f / (float)m;
            const float ddL = (dtL_ - dL_) * inv, ddR = (dtR_ - dR_) * inv;
            const float dg = (gainT_ - gain_) * inv;
            const float da = (alphaT_ - alpha_) * inv;
            for (int k = 0; k < m; ++k)
            {
                const float xl = inL[pos + k], xr = inR[pos + k];
                if (patch_ == 1)    // Echo: fixed tap from this channel's own ring, back into the record input at half gain
                {
                    rl[w_] = tapeIn(xl + echoG_ * readTape(rl, w_, echoD_), envL_);
                    rr[w_] = tapeIn(xr + echoG_ * readTape(rr, w_, echoD_), envR_);
                }
                else if (patch_ == 2) { rl[w_] = xl; rr[w_] = xr; }    // Post: record clean
                else { rl[w_] = tapeIn(xl, envL_); rr[w_] = tapeIn(xr, envR_); }
                dL_ += ddL; dR_ += ddR; gain_ += dg; alpha_ += da;
                float wl = readTape(rl, w_, dL_), wr = readTape(rr, w_, dR_);
                if (ghost_)
                {
                    const float g1 = std::min(dL_ + ghost1_, (float)(kRing - 8)), g2 = std::min(dL_ + ghost2_, (float)(kRing - 8));
                    const float gl = ghostA_ * readTape(rl, w_, g1) + ghostB_ * readTape(rl, w_, g2);
                    const float gr = ghostA_ * readTape(rr, w_, std::min(dR_ + ghost1_, (float)(kRing - 8))) +
                                     ghostB_ * readTape(rr, w_, std::min(dR_ + ghost2_, (float)(kRing - 8)));
                    gLpL_ += 0.25f * (gl - gLpL_); gLpR_ += 0.25f * (gr - gLpR_);
                    wl += gLpL_; wr += gLpR_;
                }
                wl *= gain_; wr *= gain_;
                lpL_ += alpha_ * (wl - lpL_); lpR_ += alpha_ * (wr - lpR_);
                float yl = lpL_, yr = lpR_;
                if (bump_) { yl = bumpL_.run(yl); yr = bumpR_.run(yr); }
                if (bite_ > 0.0005f)
                {
                    yl -= bite_ * eaten(yl, lowAL_, lowBL_); yr -= bite_ * eaten(yr, lowAR_, lowBR_);
                }
                if (hissAmp_ > 0.0f)
                {
                    const float nl = rng_.next(), nr = rng_.next();
                    yl += hissAmp_ * (nl - hissL_); yr += hissAmp_ * (nr - hissR_);
                    hissL_ = nl; hissR_ = nr;
                }
                if (noiseAmp_ > 0.0f) { yl += noiseAmp_ * brng_.next(); yr += noiseAmp_ * brng_.next(); }
                if (crackleAmp_ > 0.0f) { yl += crackleAmp_ * rng_.next(); yr += crackleAmp_ * rng_.next(); }
                if (patch_ == 2) { yl = tapeIn(yl, envPL_); yr = tapeIn(yr, envPR_); }   // Post: squash the worm's output
                float ol = (xl * dry_ + yl * wet_) * levelLin_, orr = (xr * dry_ + yr * wet_) * levelLin_;
                if (eng_ != engT_) { eng_ += eng_ < engT_ ? std::min(engStep_, engT_ - eng_) : -std::min(engStep_, eng_ - engT_); }
                if (eng_ < 1.0f) { ol = ol * eng_ + xl * (1.0f - eng_); orr = orr * eng_ + xr * (1.0f - eng_); }
                outL[pos + k] = std::min(0.999f, std::max(-0.999f, ol));
                outR[pos + k] = std::min(0.999f, std::max(-0.999f, orr));
                w_ = (w_ + 1) & kMask;
            }
            dL_ = dtL_; dR_ = dtR_; gain_ = gainT_; alpha_ = alphaT_;
            pos += m;
        }
    }

private:
    // ---- per-sample helpers ------------------------------------------------------------------------------------
    float tapeIn(float x, float& env) const
    {
        if (satK_ <= 0.0f) return x;
        const float a = std::fabs(x);
        env += (a - env) * (a > env ? 0.02f : 0.0004f);
        const float c = x / (1.0f + cg_ * env);
        const float y = softClip(c * drive_) * norm_;
        return x + satK_ * (y - x);
    }

    // The band Gnaw eats, per Diet: highs / lows / mids (one-pole splits at 400 Hz and 3 kHz).
    float eaten(float x, float& la, float& lb)
    {
        la += kA_ * (x - la);
        lb += kB_ * (x - lb);
        return s_.diet == kLows ? la : (s_.diet == kMids ? lb - la : x - lb);
    }

    // ---- control rate -------------------------------------------------------------------------------------------
    static float onePole(float dt, float tau) { return 1.0f - std::exp(-dt / tau); }

    void control(float dt)
    {
        const float a = clamp01(s_.abuse * 0.01f), sp = clamp01(s_.speed * 0.01f), ag = clamp01(s_.age * 0.01f);
        const float sa = clamp01(s_.saturate * 0.01f), co = clamp01(s_.collar * 0.01f), wild = 1.0f - co;
        const float mix = clamp01(s_.mix * 0.01f);
        const float rm = 0.25f * std::exp2(4.0f * sp);                  // rate multiplier 0.25 .. 4
        const float kw = onePole(dt, 0.04f);
        const bool bend = s_.bend;
        patch_ = bend ? std::min(2, std::max(0, s_.bPatch)) : 0;
        echoD_ = std::min(0.19f * fs_, (float)(kRing - 8));
        const float bSl = bend ? clamp01(s_.slither * 0.01f) : 0.0f, bGn = bend ? clamp01(s_.gnaw * 0.01f) : 0.0f;
        const float bSp = bend ? clamp01(s_.spool * 0.01f) : 0.0f, bSm = bend ? clamp01(s_.slime * 0.01f) : 0.0f;
        const float bBu = bend ? clamp01(s_.burrow * 0.01f) : 0.0f, bHa = bend ? clamp01(s_.hatch * 0.01f) : 0.0f;

        // --- which faces are live (Possessed re-rolls at random, or rotates when the collar is tight) ---
        float tgt[kNumReal] = {};
        if (s_.face == kPossessed)
        {
            posTimer_ -= dt;
            if (posTimer_ <= 0.0f)
            {
                posTimer_ = nextInterval(rng_, 1.2f, co);
                if (co > 0.85f) { posIdx_ = (posIdx_ + 1) % kNumReal; for (int i = 0; i < kNumReal; ++i) wt_[i] = i == posIdx_ ? 1.0f : 0.0f; }
                else
                {
                    int cnt = 0;
                    for (int i = 0; i < kNumReal; ++i) { wt_[i] = rng_.uni() < 0.5f ? 1.0f : 0.0f; cnt += wt_[i] > 0.5f; }
                    if (cnt == 0) wt_[std::min(kNumReal - 1, (int)(rng_.uni() * kNumReal))] = 1.0f;
                }
            }
            for (int i = 0; i < kNumReal; ++i) tgt[i] = wt_[i];
        }
        else
        {
            const int f = std::min(kNumReal - 1, std::max(0, s_.face));
            tgt[f] = 1.0f;
        }
        for (int i = 0; i < kNumReal; ++i) wgt_[i] += (tgt[i] - wgt_[i]) * kw;

        // --- Warble ---
        float offW = 0.0f, depthW = 0.0f;
        {
            const float n1 = wn_.step(rng_, 600, onePole(dt, 0.6f)), n2 = wn2_.step(rng_, 900, onePole(dt, 0.8f));
            const float n3 = wn3_.step(rng_, 1200, onePole(dt, 1.0f));
            const float f1 = 0.5f * rm * (1.0f + 0.6f * wild * n1);
            ph1_ = wrap(ph1_ + 2.0f * kPi * f1 * dt); ph2_ = wrap(ph2_ + 2.0f * kPi * f1 * 2.37f * dt);
            depthW = std::max(0.0f, 0.012f * a * std::sqrt(a) * (1.0f + 0.8f * wild * n2));
            offW = depthW * (std::sin(ph1_) + 0.35f * std::sin(ph2_) + 0.5f * wild * n3);
        }
        // --- Flutter ---
        float offF = 0.0f, depthF = 0.0f;
        {
            const float n4 = wn4_.step(rng_, 300, onePole(dt, 0.3f));
            const float f = (4.5f * rm + 3.0f) * (1.0f + 0.25f * wild * n4);
            phf_ = wrap(phf_ + 2.0f * kPi * f * dt);
            depthF = std::max(0.0f, 0.0012f * std::pow(a, 1.4f) * (1.0f + 0.7f * wild * n4));
            offF = depthF * (std::sin(phf_) + 0.5f * std::sin(2.7f * phf_) + 0.6f * wild * rng_.next());
        }
        // --- Dropout ---
        {
            dropTimer_ -= dt;
            if (dropTimer_ <= 0.0f)
            {
                dropTimer_ = nextInterval(rng_, (2.6f - 2.3f * a) / std::sqrt(rm), co);
                if (wgt_[kDropout] > 0.05f && a > 0.01f)
                    dropLeft_ = (0.02f + 0.14f * a) * (co > 0.99f ? 1.0f : 0.5f + wild * rng_.uni() + co * 0.5f);
            }
            const float floorG = std::max(0.0f, 1.0f - 1.15f * a);
            const bool in = dropLeft_ > 0.0f;
            if (in) dropLeft_ -= dt;
            dropG_ += ((in ? floorG : 1.0f) - dropG_) * onePole(dt, in ? 0.0015f : 0.012f);
        }
        // --- Chewed ---
        float kickMax = 0.0007f + 0.006f * a;
        {
            chewTimer_ -= dt;
            if (chewTimer_ <= 0.0f)
            {
                chewTimer_ = nextInterval(rng_, (2.2f - 1.9f * a) / std::sqrt(rm), co);
                if (wgt_[kChewed] > 0.05f && a > 0.01f) { chewBurst_ = 2 + (int)(3.0f * a * (co > 0.99f ? 1.0f : rng_.uni())); chewGap_ = 0.0f; }
            }
            if (chewBurst_ > 0)
            {
                chewGap_ -= dt;
                if (chewGap_ <= 0.0f)
                {
                    --chewBurst_;
                    chewGap_ = co > 0.99f ? 0.025f : 0.012f + 0.03f * rng_.uni();
                    const float sg = co > 0.99f ? ((chewBurst_ & 1) ? 1.0f : -1.0f) : (rng_.next() < 0.0f ? -1.0f : 1.0f);
                    chewOff_ += sg * kickMax * (co > 0.99f ? 1.0f : 0.6f + 0.8f * rng_.uni());
                    chewG_ = std::min(chewG_, 1.0f - 0.55f * a * (co > 0.99f ? 0.7f : 0.4f + 0.6f * rng_.uni()));
                    crackle_ = std::max(crackle_, 0.06f * a * (0.5f + 0.5f * rng_.uni()));
                }
            }
            chewOff_ *= std::exp(-dt / 0.045f);
            chewG_ += (1.0f - chewG_) * onePole(dt, 0.03f);
            crackle_ *= std::exp(-dt / 0.012f);
            chewOff_ = std::min(2.2f * kickMax, std::max(-2.2f * kickMax, chewOff_));
        }
        // --- Drag ---
        {
            const float xMax = std::min(0.9f, (float)(kRing - 8192) / fs_ - 0.2f);
            if (wgt_[kDrag] < 0.02f && dragPhase_ == 0) { dragX_ = 0.0f; }
            if (dragPhase_ == 0)
            {
                dragV_ = 1.0f;
                dragTimer_ -= dt;
                if (dragTimer_ <= 0.0f && wgt_[kDrag] > 0.05f && a > 0.01f)
                {
                    dragVt_ = 1.0f - 0.88f * a * (co > 0.99f ? 1.0f : 0.7f + 0.3f * rng_.uni());
                    dragHold_ = co > 0.99f ? 0.6f : 0.15f + 0.9f * rng_.uni();
                    dragPhase_ = 1;
                }
                else if (dragTimer_ <= 0.0f) dragTimer_ = nextInterval(rng_, (7.0f - 5.0f * a) / std::sqrt(rm), co);
            }
            else if (dragPhase_ == 1 || dragPhase_ == 2)
            {
                dragV_ += (dragVt_ - dragV_) * onePole(dt, 0.35f / std::sqrt(rm));
                dragX_ += (1.0f - dragV_) * dt;
                if (dragPhase_ == 1 && std::fabs(dragV_ - dragVt_) < 0.03f) dragPhase_ = 2;
                if (dragPhase_ == 2) { dragHold_ -= dt; if (dragHold_ <= 0.0f) dragPhase_ = 3; }
                if (dragX_ >= xMax) { dragX_ = xMax; dragPhase_ = 3; }
            }
            else
            {
                dragV_ = 1.0f + std::min(0.6f, dragX_ * 5.0f + 0.05f);
                dragX_ += (1.0f - dragV_) * dt;
                if (dragX_ <= 0.0f)
                {
                    dragX_ = 0.0f; dragV_ = 1.0f; dragPhase_ = 0;
                    dragTimer_ = nextInterval(rng_, (7.0f - 5.0f * a) / std::sqrt(rm), co);
                }
            }
        }

        // --- the face outputs, weighted ---
        float off = wgt_[kWarble] * offW + wgt_[kFlutter] * offF + wgt_[kChewed] * chewOff_ + wgt_[kDrag] * dragX_;
        float head = wgt_[kWarble] * depthW * 1.9f + wgt_[kFlutter] * depthF * 2.0f + wgt_[kChewed] * kickMax * 2.2f;
        float gain = (1.0f - wgt_[kDropout] * (1.0f - dropG_)) * (1.0f - wgt_[kChewed] * (1.0f - chewG_));
        const float dull = std::max(wgt_[kDropout] * (1.0f - dropG_) * 0.9f, wgt_[kChewed] * (1.0f - chewG_) * 0.6f);
        float crack = wgt_[kChewed] * crackle_;
        float offR = off;

        // --- the bends (every term is exactly absent while its knob is 0 or Bend is down) ---
        float fcCap = 1.0e9f;
        float pop = 0.0f;
        ghost_ = false; ghostA_ = ghostB_ = 0.0f;
        if (bSl > 0.0f)
        {
            phS_ = wrap(phS_ + 2.0f * kPi * 0.9f * dt);
            const float d = 0.006f * bSl;
            off += d * std::sin(phS_);
            offR += d * std::sin(phS_ + 1.3f);
            head += d * 1.1f;
        }
        if (bSp > 0.0f)
        {
            spoolP_ += (0.1f * bSp * bwn_[0].step(brng_, 2000, onePole(dt, 1.5f)) - spoolP_) * onePole(dt, 0.5f);
            spoolX_ += (spoolP_ - 5.0f * spoolX_) * dt;
            off += spoolX_; offR += spoolX_;
            head += 0.02f * bSp;
        }
        if (bHa > 0.0f)
        {
            if (hatchN_ > 0)
            {
                hatchPhase_ += dt;
                if (hatchPhase_ >= hatchSlice_)
                {
                    hatchPhase_ -= hatchSlice_;
                    if (--hatchN_ > 0) hatchOff_ += hatchSlice_;
                    else hatchOff_ = 0.0f;
                    hatchG_ = 0.3f;
                }
            }
            else
            {
                hatchOff_ = 0.0f;
                hatchTimer_ -= dt;
                if (hatchTimer_ <= 0.0f)
                {
                    hatchTimer_ = nextInterval(brng_, 1.6f - 1.3f * bHa, 0.3f);
                    if (brng_.uni() < 0.25f + 0.75f * bHa)
                    {
                        hatchSlice_ = 0.04f + 0.09f * brng_.uni();
                        hatchN_ = 3 + (int)(4.0f * bHa * brng_.uni());
                        hatchPhase_ = 0.0f;
                    }
                }
            }
            hatchG_ += (1.0f - hatchG_) * onePole(dt, 0.004f);
            off += hatchOff_; offR += hatchOff_;
            gain *= hatchG_;
        }
        if (bGn > 0.0f)
        {
            biteTimer_ -= dt;
            if (biteTimer_ <= 0.0f)
            {
                biteTimer_ = nextInterval(brng_, 1.2f / (0.3f + 3.0f * bGn), 0.2f);
                biteLeft_ = 0.015f + 0.05f * brng_.uni();
            }
            const bool in = biteLeft_ > 0.0f;
            if (in) biteLeft_ -= dt;
            bite_ += ((in ? 0.95f * bGn : 0.0f) - bite_) * onePole(dt, in ? 0.003f : 0.02f);
            kA_ = 1.0f - std::exp(-2.0f * kPi * 400.0f / fs_);
            kB_ = 1.0f - std::exp(-2.0f * kPi * 3000.0f / fs_);
        }
        else bite_ = 0.0f;
        if (bSm > 0.0f)
        {
            fcCap = 18000.0f * std::pow(0.14f, bSm);
            popTimer_ -= dt;
            if (popTimer_ <= 0.0f)
            {
                popTimer_ = nextInterval(brng_, 1.0f / (3.0f + 30.0f * bSm), 0.0f);
                popEnv_ = (0.02f + 0.08f * bSm) * (0.4f + 0.6f * brng_.uni());
            }
            popEnv_ *= std::exp(-dt / 0.0015f);
            pop = popEnv_;
        }
        noiseAmp_ = pop;
        if (bBu > 0.0f)
        {
            ghost_ = true;
            ghost1_ = 0.27f * fs_; ghost2_ = 0.54f * fs_;
            ghostA_ = 0.45f * bBu; ghostB_ = 0.2f * bBu;
        }
        else { gLpL_ = gLpR_ = 0.0f; }

        // --- tape: base lag, the filter, hiss, saturation, mix ---
        const float base = std::min(0.045f, 4.0f / fs_ + head);
        const float maxD = (float)(kRing - 4096);
        const float lo = 4.0f;
        dtL_ = std::min(maxD, std::max(lo, (base + off) * fs_));
        dtR_ = std::min(maxD, std::max(lo, (base + offR) * fs_));
        gainT_ = gain;
        float fc = 17000.0f * std::pow(0.17f, std::pow(ag, 1.2f));
        fc = std::min(fc, fcCap);
        if (dull > 0.0f) { const float q = 1.0f - 0.92f * dull; fc *= q * q; }
        fc = std::min(fc, 0.45f * fs_);
        alphaT_ = 1.0f - std::exp(-2.0f * kPi * fc / fs_);
        hissAmp_ = ag * ag * 0.012f;
        crackleAmp_ = crack;
        bump_ = ag > 0.005f;
        if (bump_ && std::fabs(ag - bumpAge_) > 1.0e-3f)
        {
            bumpAge_ = ag;
            bumpL_.peak(70.0f, 4.0f * ag, 0.8f, fs_);
            bumpR_.a1 = bumpL_.a1; bumpR_.a2 = bumpL_.a2;
            bumpR_.b0 = bumpL_.b0; bumpR_.b1 = bumpL_.b1; bumpR_.b2 = bumpL_.b2;
        }
        drive_ = 1.0f + 6.0f * std::pow(sa, 1.3f);
        norm_ = 1.0f / (1.0f + 0.35f * (drive_ - 1.0f));
        cg_ = 2.5f * sa;
        satK_ = std::min(1.0f, sa * 3.0f);
        if (sa <= 0.0f) satK_ = 0.0f;
        // Echo patch: half gain, less when the tape stage amplifies quiet signals, so the repeats always die away
        // (the loop gain for small signals stays at or under 0.85 at every Saturate setting)
        echoG_ = std::min(0.5f, 0.85f / std::max(1.0f, 1.0f + satK_ * (drive_ * norm_ - 1.0f)));
        wet_ = mix; dry_ = 1.0f - mix;
        engT_ = s_.engage ? 1.0f : 0.0f; engStep_ = 1.0f / (0.005f * fs_);
        levelLin_ = std::pow(10.0f, std::min(12.0f, std::max(-24.0f, s_.level)) / 20.0f);
    }

    static float wrap(float p) { return p > 2.0f * kPi ? p - 2.0f * kPi : p; }

    // ---- state --------------------------------------------------------------------------------------------------
    std::vector<float> ringL_, ringR_;
    int w_ = 0;
    float fs_ = 48000.0f;
    Settings s_;
    Rng rng_{ 0x7A9E1u }, brng_{ 0xBEEF5u };
    Wander wn_, wn2_, wn3_, wn4_, bwn_[2];
    float wt_[kNumReal] = {}, wgt_[kNumReal] = {};
    float ph1_ = 0, ph2_ = 0, phf_ = 0;
    float dropTimer_ = 1, dropLeft_ = 0, dropG_ = 1;
    float chewTimer_ = 1, chewGap_ = 0, chewOff_ = 0, chewG_ = 1, crackle_ = 0;
    int chewBurst_ = 0;
    int dragPhase_ = 0;
    float dragTimer_ = 3, dragV_ = 1, dragVt_ = 1, dragX_ = 0, dragHold_ = 0;
    float posTimer_ = 1;
    int posIdx_ = 0;
    // bends
    float phS_ = 0, spoolX_ = 0, spoolP_ = 0;
    float biteTimer_ = 1, biteLeft_ = 0, bite_ = 0, kA_ = 0.05f, kB_ = 0.3f;
    float popTimer_ = 0.5f, popEnv_ = 0;
    float hatchTimer_ = 1, hatchPhase_ = 0, hatchSlice_ = 0.06f, hatchOff_ = 0, hatchG_ = 1;
    int hatchN_ = 0;
    bool ghost_ = false;
    float ghost1_ = 0, ghost2_ = 0, ghostA_ = 0, ghostB_ = 0;
    // per-block targets and per-sample state
    float dL_ = 64, dR_ = 64, dtL_ = 64, dtR_ = 64, gain_ = 1, gainT_ = 1, alpha_ = 1, alphaT_ = 1;
    float lpL_ = 0, lpR_ = 0, gLpL_ = 0, gLpR_ = 0, envL_ = 0, envR_ = 0;
    float envPL_ = 0, envPR_ = 0, echoD_ = 9120, echoG_ = 0.5f;    // Post-patch envelopes; Echo tap (samples) and its gain
    int patch_ = 0;                                 // active patch: 0 Norm, 1 Echo, 2 Post (0 while Bend is down)
    float lowAL_ = 0, lowAR_ = 0, lowBL_ = 0, lowBR_ = 0, hpL_ = 0, hpR_ = 0;
    float hissL_ = 0, hissR_ = 0, hissAmp_ = 0, crackleAmp_ = 0, noiseAmp_ = 0;
    Bq bumpL_, bumpR_;
    float bumpAge_ = -1;
    bool bump_ = false;
    float eng_ = 1, engT_ = 1, engStep_ = 0.004f;
    float drive_ = 1, norm_ = 1, cg_ = 0, satK_ = 0, wet_ = 1, dry_ = 0, levelLin_ = 1;
};

}  // namespace tw
