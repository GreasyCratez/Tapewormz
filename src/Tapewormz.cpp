// Tapewormz.cpp - Tapewormz: a tape machine with something living in it. Insert effect for standalone MPCs.
//
// SPDX-License-Identifier: MIT
//
// Inspired by Freakshow Industries' Mishby (a tape abomination with six faces of dysfunction): our own design.
// The DSP lives in src/tw_engine.h, the parameter list in src/tw_params.h and the factory programs in
// src/tw_programs.h (all shared with the tests). This file declares the parameters, feeds the engine and formats
// the values for the screen.
//
// Threads: built the MoodRing 0.1.3 way. No threads, no host calls (the one exception: after a preset pick, see gc_preset_report.h), no writes to its own parameters. prepare() and
// reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag and the engine
// is reset at the start of the next block, on the audio thread.
//
// MIDI: the MPC gives effects no MIDI and drops plugin MIDI output, so there is no MIDI code.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "tw_engine.h"
#include "tw_params.h"
#include "tw_programs.h"

#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace twp;

class Tapewormz : public mpc::Plugin
{
public:
    Tapewormz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 100.0f, def, "", 0)); };
        addParam(floatParam("level", "Level", -24.0f, 12.0f, 0.0f, "dB", 1));
        addParam(choiceParam("face", "Face", { "Warble", "Flutter", "Dropout", "Chewed", "Drag", "Possessed" }, 0));
        knob("abuse", "Abuse", 50);
        knob("speed", "Speed", 40);
        knob("age", "Age", 5);
        knob("saturate", "Saturate", 25);
        knob("collar", "Collar", 50);
        knob("mix", "Mix", 100);
        // BENT page: circuit bends, plugin-only, all inert while Bend is down
        knob("b_slither", "Slither", 0);
        knob("b_gnaw", "Gnaw", 0);
        knob("b_spool", "Spool", 0);
        knob("b_slime", "Slime", 0);
        knob("b_burrow", "Burrow", 0);
        knob("b_hatch", "Hatch", 0);
        addParam(choiceParam("b_diet", "Diet", { "Highs", "Lows", "Mids" }, 0));
        addParam(boolParam("b_bend", "Bend", false));
        addParam(boolParam("engage", "Engage", true));   // footswitch, appended in 0.2.0
        addParam(choiceParam("b_patch", "Patch", { "Norm", "Echo", "Post" }, 0));   // re-patch, only while Bend is up
        if (numParams() != kNumParams) mpc::log("Tapewormz: parameter count mismatch");

        std::vector<float> def((size_t)numParams());
        for (int i = 0; i < numParams(); ++i) def[(size_t)i] = param(i).def;
        for (int k = 0; k < kNumPrograms; ++k)
        {
            std::vector<float> v = def;
            for (int j = 0; j < kPrograms[k].n; ++j) v[(size_t)kPrograms[k].kv[j].p] = kPrograms[k].kv[j].v;
            addProgram(kPrograms[k].name, v);
        }
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { engine_.prepare((float)newFs); resetPending_.store(false); }
        else if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        tw::Settings s;
        s.level = pv(kLevel);
        s.face = (int)std::lround(pv(kFace));
        s.abuse = pv(kAbuse); s.speed = pv(kSpeed); s.age = pv(kAge); s.saturate = pv(kSaturate);
        s.collar = pv(kCollar); s.mix = pv(kMix);
        s.bend = pv(kBend) >= 0.5f;
        s.slither = pv(kBSlither); s.gnaw = pv(kBGnaw); s.spool = pv(kBSpool);
        s.slime = pv(kBSlime); s.burrow = pv(kBBurrow); s.hatch = pv(kBHatch);
        s.diet = (int)std::lround(pv(kBDiet));
        s.engage = pv(kEngage) >= 0.5f;
        s.bPatch = std::min(2, std::max(0, (int)std::lround(pv(kBPatch))));
        engine_.set(s);

        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, ctx.numFrames);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[32];
        if (index == kLevel) { std::snprintf(buf, sizeof buf, "%+.1f dB", (double)v); out = buf; return true; }
        if (index >= kBSlither && index <= kBHatch && v < 0.5f) { out = "Off"; return true; }
        if (index == kSpeed)
        {
            std::snprintf(buf, sizeof buf, "x%.2f", 0.25 * std::exp2(4.0 * (double)v * 0.01));
            out = buf; return true;
        }
        if (index == kCollar)
        {
            out = v < 10.0f ? "Wild" : (v > 90.0f ? "Locked" : "");
            if (!out.empty()) return true;
        }
        if (index != kFace && index != kBDiet && index != kBend && index != kEngage && index != kBPatch && index < kNumParams)
        {
            std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround((double)v));
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Tapewormz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('T', 'p', 'W', 'm');   // == "uid" in plugin.json
        i.version = 3010;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    float pv(int i) const { return param(i).toPlain(getNormalised(i)); }

    tw::Engine engine_;
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Tapewormz)
