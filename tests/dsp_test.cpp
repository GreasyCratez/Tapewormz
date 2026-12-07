// DSP tests for src/tw_engine.h and the factory programs (no plugin framework).
// Build and run: python tools/run_tests.py (or tools/build_all.py).
#include "tw_engine.h"
#include "tw_params.h"
#include "tw_programs.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <memory>
#include <vector>

using namespace tw;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static float FS = 48000.0f;

// A neutral machine: nothing but the lag.
static Settings clean()
{
    Settings s;
    s.abuse = 0; s.age = 0; s.saturate = 0; s.collar = 50; s.mix = 100; s.speed = 40; s.level = 0; s.face = kWarble;
    return s;
}

struct Out { std::vector<float> L, R; };

// Renders n samples of input f(i) (same on both channels unless fr is given) with random-ish block sizes.
static Out render(const Settings& s, int n, const std::function<float(int)>& f, const std::function<void(int, Settings&)>& each = nullptr,
                  bool varBlocks = true, const std::function<float(int)>& fr = nullptr, float fs = 48000.0f)
{
    std::unique_ptr<Engine> e(new Engine());
    e->prepare(fs);
    Settings cur = s;
    Out o; o.L.assign((size_t)n, 0.0f); o.R.assign((size_t)n, 0.0f);
    std::vector<float> a(512), b(512), c(512), d(512);
    const int sizes[] = { 128, 32, 512, 77, 256, 64, 480, 100 };
    int bi = 0;
    for (int i = 0; i < n;)
    {
        const int m = std::min(varBlocks ? sizes[bi++ % 8] : 128, n - i);
        for (int k = 0; k < m; ++k) { a[(size_t)k] = f(i + k); b[(size_t)k] = fr ? fr(i + k) : a[(size_t)k]; }
        if (each) each(i, cur);
        e->set(cur);
        e->process(a.data(), b.data(), c.data(), d.data(), m);
        for (int k = 0; k < m; ++k) { o.L[(size_t)(i + k)] = c[(size_t)k]; o.R[(size_t)(i + k)] = d[(size_t)k]; }
        i += m;
    }
    return o;
}

static bool ok(const Out& o, float lim = 0.9995f)
{
    for (size_t i = 0; i < o.L.size(); ++i)
        if (!std::isfinite(o.L[i]) || !std::isfinite(o.R[i]) || std::fabs(o.L[i]) > lim || std::fabs(o.R[i]) > lim) return false;
    return true;
}
static float rms(const std::vector<float>& x, int a, int b)
{
    double s = 0; for (int i = a; i < b; ++i) s += (double)x[(size_t)i] * x[(size_t)i];
    return (float)std::sqrt(s / std::max(1, b - a));
}
static float peak(const std::vector<float>& x) { float p = 0; for (float v : x) p = std::max(p, std::fabs(v)); return p; }

static float sine(int i, float f, float amp = 0.5f) { return amp * std::sin(2.0f * kPi * f * (float)i / FS); }

// Instantaneous frequency (Hz) from upward zero crossings of a sine: returns the periods' frequencies.
static std::vector<float> freqs(const std::vector<float>& x, int from)
{
    std::vector<float> out; double last = -1;
    for (size_t i = (size_t)from + 1; i < x.size(); ++i)
        if (x[i - 1] < 0.0f && x[i] >= 0.0f)
        {
            const double t = (double)i - 1 + (double)(-x[i - 1]) / (double)(x[i] - x[i - 1]);
            if (last >= 0) out.push_back((float)(FS / (t - last)));
            last = t;
        }
    return out;
}

// Dips in a windowed level (5 ms): returns the times (s) at which the level falls below `frac` of its median.
static std::vector<float> dips(const std::vector<float>& x, float frac)
{
    const int win = (int)(0.005f * FS);
    std::vector<float> lv;
    for (size_t i = 0; i + (size_t)win < x.size(); i += (size_t)win) lv.push_back(rms(x, (int)i, (int)i + win));
    std::vector<float> srt = lv; std::sort(srt.begin(), srt.end());
    const float med = srt[srt.size() / 2];
    std::vector<float> t; bool low = false;
    for (size_t k = 0; k < lv.size(); ++k)
    {
        const bool nl = lv[k] < frac * med;
        if (nl && !low) t.push_back((float)k * (float)win / FS);
        low = nl;
    }
    return t;
}
// the periods that are plausibly the tone (zero crossings of added crackle give wild values)
static float spreadIn(const std::vector<float>& f, float lo, float hi)
{
    float mn = 1e9f, mx = 0;
    for (float v : f) if (v > lo && v < hi) { mn = std::min(mn, v); mx = std::max(mx, v); }
    return mx > mn ? mx - mn : 0.0f;
}
static float cv(const std::vector<float>& t)
{
    if (t.size() < 4) return -1.0f;
    std::vector<float> g; for (size_t i = 1; i < t.size(); ++i) g.push_back(t[i] - t[i - 1]);
    double m = 0, v = 0; for (float x : g) m += x; m /= (double)g.size();
    for (float x : g) v += (x - m) * (x - m);
    return (float)(std::sqrt(v / (double)g.size()) / m);
}

static void testTransparent()
{
    Settings s = clean();
    const Out o = render(s, 48000, [](int i) { return sine(i, 440.0f); });
    // abuse 0, age 0, saturate 0: the output is the input, a few samples later
    float err = 0; int lag = 4;
    for (int i = 600; i < 48000; ++i) err = std::max(err, std::fabs(o.L[(size_t)i] - sine(i - lag, 440.0f)));
    CHECK(err < 8e-3f, "clean machine is not transparent: err %g", (double)err);
    std::printf("clean machine: max error vs delayed input %.2g\n", (double)err);
}

static void testWarble()
{
    const int N = (int)(20 * FS);
    Settings lo = clean(); lo.face = kWarble; lo.abuse = 0;
    Settings hi = clean(); hi.face = kWarble; hi.abuse = 80; hi.speed = 60; hi.collar = 100;
    const Out a = render(lo, N, [](int i) { return sine(i, 1000.0f); });
    const Out b = render(hi, N, [](int i) { return sine(i, 1000.0f); });
    auto spread = [](const std::vector<float>& f) { float mn = 1e9f, mx = 0; for (float v : f) { mn = std::min(mn, v); mx = std::max(mx, v); } return mx - mn; };
    const float sa = spread(freqs(a.L, 4800)), sb = spread(freqs(b.L, 4800));
    CHECK(sa < 5.0f, "warble at abuse 0 moves the pitch by %g Hz", (double)sa);
    CHECK(sb > 40.0f, "warble at abuse 80 barely moves the pitch (%g Hz)", (double)sb);
    std::printf("Warble: pitch spread %.1f Hz at Abuse 0, %.1f Hz at Abuse 80 (1 kHz tone)\n", (double)sa, (double)sb);
}

static void testFlutter()
{
    const int N = (int)(10 * FS);
    Settings hi = clean(); hi.face = kFlutter; hi.abuse = 80; hi.collar = 100;
    const Out b = render(hi, N, [](int i) { return sine(i, 1000.0f); });
    const auto f = freqs(b.L, 4800);
    float mn = 1e9f, mx = 0; for (float v : f) { mn = std::min(mn, v); mx = std::max(mx, v); }
    CHECK(mx - mn > 30.0f, "flutter spread only %g Hz", (double)(mx - mn));
    std::printf("Flutter: pitch spread %.1f Hz at Abuse 80\n", (double)(mx - mn));
}

static void testDropoutAndCollar()
{
    const int N = (int)(40 * FS);
    Settings s = clean(); s.face = kDropout; s.abuse = 85; s.speed = 60;
    s.collar = 100;
    const Out st = render(s, N, [](int i) { return sine(i, 300.0f); });
    s.collar = 0;
    const Out wi = render(s, N, [](int i) { return sine(i, 300.0f); });
    const auto ts = dips(st.L, 0.4f), tw_ = dips(wi.L, 0.4f);
    const float cs = cv(ts), cw = cv(tw_);
    std::printf("Dropout: %zu dips steady (gap CV %.2f), %zu wild (gap CV %.2f)\n", ts.size(), (double)cs, tw_.size(), (double)cw);
    CHECK(ts.size() >= 8 && tw_.size() >= 8, "too few dropouts (%zu / %zu)", ts.size(), tw_.size());
    CHECK(cs >= 0.0f && cs < 0.15f, "Collar 100 dropouts are not regular (CV %g)", (double)cs);
    CHECK(cw > 0.35f, "Collar 0 dropouts are not random enough (CV %g)", (double)cw);
}

static void testDrag()
{
    const int N = (int)(40 * FS);
    Settings s = clean(); s.face = kDrag; s.abuse = 90; s.speed = 50; s.collar = 100;
    const Out o = render(s, N, [](int i) { return sine(i, 1000.0f); });
    const auto f = freqs(o.L, 4800);
    float mn = 1e9f, mx = 0; for (float v : f) { mn = std::min(mn, v); mx = std::max(mx, v); }
    std::printf("Drag: pitch of a 1 kHz tone ranges %.0f .. %.0f Hz\n", (double)mn, (double)mx);
    CHECK(mn < 500.0f, "drag never slows the tape (min %g Hz)", (double)mn);
    CHECK(mx > 1050.0f, "drag never spins back up (max %g Hz)", (double)mx);
}

static void testChewed()
{
    const int N = (int)(20 * FS);
    Settings s = clean(); s.face = kChewed; s.abuse = 80; s.speed = 50; s.collar = 50;
    const Out o = render(s, N, [](int i) { return sine(i, 1000.0f); });
    const auto f = freqs(o.L, 4800);
    const float sp = spreadIn(f, 600.0f, 1600.0f);
    const auto d = dips(o.L, 0.7f);
    std::printf("Chewed: pitch spread %.0f Hz (600..1600 Hz band), %zu dips\n", (double)sp, d.size());
    CHECK(sp > 60.0f, "chewed makes no pitch blips (%g Hz spread)", (double)sp);
    CHECK(d.size() >= 4, "chewed makes no dips (%zu)", d.size());
}

static void testPossessed()
{
    const int N = (int)(30 * FS);
    Settings s = clean(); s.face = kPossessed; s.abuse = 70; s.collar = 10;
    const Out o = render(s, N, [](int i) { return sine(i, 1000.0f); });
    const auto f = freqs(o.L, 4800);
    const float sp = spreadIn(f, 400.0f, 2000.0f);
    CHECK(sp > 100.0f, "possessed does nothing (%g Hz)", (double)sp);
    CHECK(ok(o), "possessed not finite / over full scale");
    std::printf("Possessed: pitch spread %.0f Hz (400..2000 Hz band)\n", (double)sp);
}

static void testAgeSaturate()
{
    Settings s = clean(); s.age = 100;
    const int N = (int)(2 * FS);
    const Out o = render(s, N, [](int) { return 0.0f; });
    const float hiss = rms(o.L, 4800, N);
    CHECK(hiss > 0.0005f && hiss < 0.05f, "age hiss level odd: %g", (double)hiss);
    // HF loss
    const Out t = render(s, N, [](int i) { return sine(i, 10000.0f); });
    const Out t0 = render(clean(), N, [](int i) { return sine(i, 10000.0f); });
    CHECK(rms(t.L, 24000, N) < 0.5f * rms(t0.L, 24000, N), "age does not roll off the highs");
    // saturation compresses a loud signal relative to a quiet one
    Settings sa = clean(); sa.saturate = 100;
    const Out q = render(sa, N, [](int i) { return sine(i, 200.0f, 0.05f); });
    const Out l = render(sa, N, [](int i) { return sine(i, 200.0f, 0.8f); });
    const float gq = rms(q.L, 24000, N) / (0.05f * 0.7071f), gl = rms(l.L, 24000, N) / (0.8f * 0.7071f);
    std::printf("Saturate: gain on a quiet tone %.2f, on a loud tone %.2f; Age 100 hiss %.4f rms\n", (double)gq, (double)gl, (double)hiss);
    CHECK(gl < 0.85f * gq, "saturate does not compress");
}

static Settings randomSettings(Rng& r, bool bend)
{
    Settings s;
    s.level = -12.0f + 14.0f * r.uni(); s.face = (int)(r.uni() * 5.999f);
    s.abuse = 100 * r.uni(); s.speed = 100 * r.uni(); s.age = 100 * r.uni(); s.saturate = 100 * r.uni();
    s.collar = 100 * r.uni(); s.mix = 100 * r.uni();
    s.bend = bend;
    s.slither = 100 * r.uni(); s.gnaw = 100 * r.uni(); s.spool = 100 * r.uni(); s.slime = 100 * r.uni();
    s.burrow = 100 * r.uni(); s.hatch = 100 * r.uni(); s.diet = (int)(r.uni() * 2.999f);
    s.bPatch = (int)(r.uni() * 2.999f);
    return s;
}

static void testBendIdentity()
{
    Rng r(77);
    int bad = 0;
    for (int face = 0; face < kNumFaces; ++face)
    {
        Settings stock = randomSettings(r, false);
        stock.face = face; stock.level = 0; stock.mix = 70; stock.bPatch = 0;   // Patch 0: Bend On + knobs 0 is stock
        Settings knobs = stock;    // same, but with every bend knob up (Bend still down)
        knobs.slither = 90; knobs.gnaw = 90; knobs.spool = 90; knobs.slime = 90; knobs.burrow = 90; knobs.hatch = 90; knobs.diet = 2;
        Settings zero = stock; zero.bend = true;   // Bend up, every bend knob at 0
        zero.slither = zero.gnaw = zero.spool = zero.slime = zero.burrow = zero.hatch = 0;
        Settings on = knobs; on.bend = true;
        Settings p1 = knobs, p2 = knobs; p1.bPatch = 1; p2.bPatch = 2;   // Bend still down: Patch must do nothing
        auto in = [](int i) { return 0.4f * std::sin(0.031f * (float)i) + 0.2f * std::sin(0.0071f * (float)i); };
        const int N = (int)(6 * FS);
        const Out a = render(stock, N, in), b = render(knobs, N, in), c = render(zero, N, in), d = render(on, N, in);
        const Out e1 = render(p1, N, in), e2 = render(p2, N, in);
        const bool pOff = a.L == e1.L && a.R == e1.R && a.L == e2.L && a.R == e2.R;
        if (!pOff) { ++bad; std::printf("  face %d: Patch 1/2 with Bend Off changed the sound\n", face); }
        const bool ab = a.L == b.L && a.R == b.R, ac = a.L == c.L && a.R == c.R;
        bool differs = false; for (size_t i = 0; i < a.L.size(); ++i) if (a.L[i] != d.L[i]) { differs = true; break; }
        if (!ab || !ac || !differs) { ++bad; std::printf("  face %d: off==knobs %d, off==zero %d, bent differs %d\n", face, ab, ac, differs); }
        CHECK(ok(d), "bent render over full scale / not finite (face %d)", face);
    }
    CHECK(bad == 0, "Bend identity failed on %d faces", bad);
    std::printf("Bend Off bit-identical to stock on all 6 faces (also Bend On with knobs at 0): %s\n", bad ? "NO" : "yes");
}

static void testPatch()
{
    const int N = (int)(6 * FS);
    auto hot = [](int i) { return 0.8f * std::sin(0.031f * (float)i) + 0.15f * std::sin(0.0071f * (float)i); };
    auto hotR = [](int i) { return 0.7f * std::sin(0.047f * (float)i + 1.0f); };
    // knobs at 0, Bend on: Patch 1 and 2 differ clearly from Patch 0 (Post needs Saturate)
    Settings z = clean(); z.bend = true; z.saturate = 80; z.abuse = 70; z.age = 100; z.face = kChewed; z.mix = 100;
    Settings z1 = z, z2 = z; z1.bPatch = 1; z2.bPatch = 2;
    const Out o0 = render(z, N, hot, nullptr, true, hotR), o1 = render(z1, N, hot, nullptr, true, hotR), o2 = render(z2, N, hot, nullptr, true, hotR);
    auto dif = [](const Out& a, const Out& b) { double s = 0; for (size_t i = 0; i < a.L.size(); ++i) s += (double)std::fabs(a.L[i] - b.L[i]) + (double)std::fabs(a.R[i] - b.R[i]); return (float)(s / (2.0 * (double)a.L.size())); };
    const float d1 = dif(o0, o1), d2 = dif(o0, o2);
    CHECK(d1 > 0.02f, "Patch Echo barely differs from Norm (%g)", (double)d1);
    CHECK(d2 > 0.01f, "Patch Post barely differs from Norm (%g)", (double)d2);
    // Echo: a click comes back ~190 ms later
    {
        Settings e = clean(); e.bend = true; e.bPatch = 1;
        const Out o = render(e, (int)FS, [](int i) { return i == 4800 ? 0.5f : 0.0f; });
        const int g = 4800 + (int)(0.19f * FS);
        float pk = 0; for (int i = g - 200; i < g + 200; ++i) pk = std::max(pk, std::fabs(o.L[(size_t)i]));
        CHECK(pk > 0.1f, "Patch Echo: no repeat at +190 ms (%g)", (double)pk);
    }
    // Echo: the repeats die away at every Saturate setting. The tape stage has gain on quiet signals, so the patch
    // scales its feedback (a fixed half gain rang for ever above about 64 % Saturate). Quiet burst, then silence.
    for (float sat : { 0.0f, 50.0f, 70.0f, 100.0f })
    {
        Settings e = clean(); e.bend = true; e.bPatch = 1; e.saturate = sat;
        const int n = (int)(8 * FS), burst = (int)(0.25f * FS);
        const Out o = render(e, n, [burst](int i) { return i < burst ? 0.05f * std::sin(0.05f * (float)i) : 0.0f; });
        auto rms = [&](int a, int b) { double s = 0; for (int i = a; i < b; ++i) s += (double)o.L[(size_t)i] * (double)o.L[(size_t)i]; return (float)std::sqrt(s / (double)(b - a)); };
        const float early = rms(burst, burst + (int)(0.5f * FS)), late = rms(n - (int)(0.5f * FS), n);
        CHECK(early > 1e-4f, "Patch Echo at Saturate %g: no repeats to measure (%g)", (double)sat, (double)early);
        CHECK(late < 0.02f * early, "Patch Echo at Saturate %g: the repeats do not die away (early %g, late %g)", (double)sat, (double)early, (double)late);
        std::printf("Patch Echo decay at Saturate %3.0f: early %.5f, late %.7f\n", (double)sat, (double)early, (double)late);
    }
    // every bend at 100 %, worst-case knobs, hot input
    for (int p = 1; p <= 2; ++p)
        for (int face = 0; face < kNumFaces; ++face)
        {
            Settings w = clean(); w.bend = true; w.bPatch = p; w.face = face; w.abuse = 100; w.speed = 100; w.age = 100; w.saturate = 100;
            w.collar = 0; w.mix = 100; w.level = 12; w.slither = w.gnaw = w.spool = w.slime = w.burrow = w.hatch = 100;
            const Out o = render(w, N, [](int i) { return 0.99f * std::sin(0.02f * (float)i) * ((i / 9000) % 2 ? 1.0f : -1.0f); });
            CHECK(ok(o), "Patch %d, face %d, every bend at 100 %%: not finite or over full scale", p, face);
        }
    // switching Patch (and Bend) every few hundred samples
    {
        Settings w = clean(); w.bend = true; w.saturate = 70; w.abuse = 70; w.age = 60; w.slither = w.gnaw = w.spool = w.slime = w.burrow = w.hatch = 100;
        w.face = kPossessed;
        Rng nr(9);
        const Out o = render(w, (int)(5 * FS), [&](int) { return 0.6f * nr.next(); },
                             [](int i, Settings& c) { c.bPatch = (i / 300) % 3; c.bend = (i / 5000) % 7 != 3; });
        CHECK(ok(o), "Patch switching: not finite or over full scale");
    }
    std::printf("Patch: Echo differs %.3f, Post differs %.3f from Norm (mean abs); worst cases and switching bounded\n", (double)d1, (double)d2);
}

static void testBendsMeasured()
{
    const int N = (int)(20 * FS);
    Settings s = clean(); s.bend = true;
    auto tone = [](int i) { return sine(i, 1000.0f); };
    {   // Slither: L and R pitch differ over time
        Settings b = s; b.slither = 100;
        const Out o = render(b, N, tone);
        const auto fl = freqs(o.L, 4800), fr = freqs(o.R, 4800);
        float mn = 1e9f, mx = 0; for (float v : fl) { mn = std::min(mn, v); mx = std::max(mx, v); }
        float dmax = 0; for (size_t i = 0; i < std::min(fl.size(), fr.size()); ++i) dmax = std::max(dmax, std::fabs(fl[i] - fr[i]));
        CHECK(mx - mn > 20.0f && dmax > 5.0f, "slither: spread %g, L-R %g", (double)(mx - mn), (double)dmax);
        std::printf("Slither: pitch spread %.0f Hz, L-R difference up to %.0f Hz\n", (double)(mx - mn), (double)dmax);
    }
    {   // Gnaw: dips
        Settings b = s; b.gnaw = 100; b.diet = kHighs;
        auto two = [](int i) { return sine(i, 6000.0f, 0.3f) + sine(i, 1000.0f, 0.3f); };
        const Out o = render(b, N, two);
        const Out ref = render(s, N, two);
        const auto d = dips(o.L, 0.85f);
        CHECK(d.size() >= 5, "gnaw: only %zu bites", d.size());
        CHECK(rms(o.L, 0, N) < rms(ref.L, 0, N), "gnaw removes nothing");
        std::printf("Gnaw: %zu bites in 20 s\n", d.size());
    }
    {   // Spool: pitch wanders
        Settings b = s; b.spool = 100;
        const Out o = render(b, N, tone);
        const auto f = freqs(o.L, 4800);
        float mn = 1e9f, mx = 0; for (float v : f) { mn = std::min(mn, v); mx = std::max(mx, v); }
        CHECK(mx - mn > 20.0f, "spool pitch spread %g", (double)(mx - mn));
        std::printf("Spool: pitch spread %.0f Hz\n", (double)(mx - mn));
    }
    {   // Burrow: ghost 0.27 s after a click
        Settings b = s; b.burrow = 100;
        const Out o = render(b, (int)FS, [](int i) { return i == 4800 ? 0.5f : 0.0f; });
        const int g = 4800 + (int)(0.27f * FS);
        float pk = 0; for (int i = g - 200; i < g + 200; ++i) pk = std::max(pk, std::fabs(o.L[(size_t)i]));
        CHECK(pk > 0.03f, "burrow ghost missing (%g)", (double)pk);
        std::printf("Burrow: ghost %.3f of a 0.5 click at +0.27 s\n", (double)pk);
    }
    {   // Hatch: a repeated slice
        Settings b = s; b.hatch = 100;
        const Out o = render(b, N, [](int i) { return 0.4f * sine(i, 440.0f, 1.0f) * (0.6f + 0.4f * std::sin(0.0009f * (float)i)); });
        const Out ref = render(s, N, [](int i) { return 0.4f * sine(i, 440.0f, 1.0f) * (0.6f + 0.4f * std::sin(0.0009f * (float)i)); });
        int diff = 0; for (int i = 0; i < N; ++i) diff += std::fabs(o.L[(size_t)i] - ref.L[(size_t)i]) > 0.02f;
        CHECK(diff > N / 50, "hatch changes almost nothing (%d)", diff);
        std::printf("Hatch: %.1f %% of the samples differ from the stock tape\n", 100.0 * diff / N);
    }
    {   // Slime: highs lost, pops
        Settings b = s; b.slime = 100;
        const Out o = render(b, N, [](int i) { return sine(i, 8000.0f); });
        const Out ref = render(s, N, [](int i) { return sine(i, 8000.0f); });
        CHECK(rms(o.L, 24000, N) < 0.5f * rms(ref.L, 24000, N), "slime keeps the highs");
        const Out q = render(b, N, [](int) { return 0.0f; });
        CHECK(peak(q.L) > 0.005f, "slime makes no pops");
    }
}

static void testPrograms()
{
    const int N = (int)(10 * FS);
    auto in = [](int i) {
        const float t = (float)i / FS;
        const float env = std::fmod(t, 0.5f) < 0.3f ? 1.0f : 0.25f;
        return 0.45f * env * (0.55f * std::sin(2.0f * kPi * 110.0f * t) + 0.3f * std::sin(2.0f * kPi * 331.0f * t) + 0.15f * std::sin(2.0f * kPi * 1570.0f * t));
    };
    for (int k = 0; k < twp::kNumPrograms; ++k)
    {
        Settings s;
        float v[twp::kNumParams] = { 0.0f, 0, 50, 40, 5, 25, 50, 100, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0 };
        for (int j = 0; j < twp::kPrograms[k].n; ++j) v[twp::kPrograms[k].kv[j].p] = twp::kPrograms[k].kv[j].v;
        s.level = v[twp::kLevel]; s.face = (int)v[twp::kFace]; s.abuse = v[twp::kAbuse]; s.speed = v[twp::kSpeed]; s.age = v[twp::kAge];
        s.saturate = v[twp::kSaturate]; s.collar = v[twp::kCollar]; s.mix = v[twp::kMix]; s.bend = v[twp::kBend] > 0.5f;
        s.slither = v[twp::kBSlither]; s.gnaw = v[twp::kBGnaw]; s.spool = v[twp::kBSpool]; s.slime = v[twp::kBSlime];
        s.burrow = v[twp::kBBurrow]; s.hatch = v[twp::kBHatch]; s.diet = (int)v[twp::kBDiet]; s.bPatch = (int)v[twp::kBPatch];
        const Out o = render(s, N, in);
        const float r = rms(o.L, 4800, N), p = peak(o.L);
        const bool good = ok(o, 0.99f) && r > 0.01f;
        std::printf("  program %-22s rms %.3f peak %.3f %s\n", twp::kPrograms[k].name, (double)r, (double)p, good ? "ok" : "BAD");
        CHECK(good, "program '%s' failed (finite / under full scale / not silent)", twp::kPrograms[k].name);
    }
}

static void testStress()
{
    const float rates[] = { 44100.0f, 48000.0f, 96000.0f };
    for (float fs : rates)
    {
        FS = fs;
        Rng r(12345);
        const int N = (int)(20 * fs);
        Settings s = randomSettings(r, true);
        auto each = [&](int i, Settings& cur) { if ((i / 128) % 3 == 0) cur = randomSettings(r, (i / 4096) % 2 == 0); };
        Rng nr(5);
        const Out o = render(s, N, [&](int) { return 0.45f * nr.next(); }, each, true, nullptr, fs);
        CHECK(ok(o), "stress at %.0f Hz: not finite or over full scale", (double)fs);
        std::printf("stress 20 s at %.0f Hz: %s\n", (double)fs, ok(o) ? "ok" : "BAD");
    }
    FS = 48000.0f;
}

static void testEngage()
{
    const int N = (int)(4 * FS);
    Settings s = clean(); s.face = kPossessed; s.abuse = 80; s.age = 60; s.saturate = 50; s.level = 6; s.mix = 60;
    auto in = [](int i) { return 0.4f * std::sin(0.03f * (float)i); };
    auto toggle = [&](int i, Settings& c) { c.engage = (i / 24000) % 2 == 0; };
    const Out o = render(s, N, in, toggle, false);
    float step = 0, stepIn = 0;
    for (int i = 1; i < N; ++i) { step = std::max(step, std::fabs(o.L[(size_t)i] - o.L[(size_t)i - 1])); stepIn = std::max(stepIn, std::fabs(in(i) - in(i - 1))); }
    int bad = 0;   // 5 ms ramp done after 2 blocks: from 24000 + 480 to 48000 the output must be the dry input
    for (int i = 24000 + 600; i < 48000; ++i) bad += o.L[(size_t)i] != in(i);
    CHECK(bad == 0, "Engage Off is not the dry input (%d samples differ)", bad);
    CHECK(step < 0.3f, "engage toggle clicks: step %g", (double)step);
    Settings on = s; on.engage = true;
    const Out a = render(on, N, in); Settings off = s; off.engage = true;
    CHECK(a.L == render(off, N, in).L, "Engage On changed the sound");
    std::printf("Engage: Off is bit-exact dry; largest sample step %.3f (input's own %.3f)\n", (double)step, (double)stepIn);
}

static void testCpu()
{
    std::unique_ptr<Engine> e(new Engine());
    e->prepare(48000.0f);
    Settings s; s.face = kPossessed; s.abuse = 80; s.age = 70; s.saturate = 60; s.bend = true;
    s.slither = 60; s.gnaw = 60; s.spool = 60; s.slime = 60; s.burrow = 60; s.hatch = 60;
    e->set(s);
    std::vector<float> a(128, 0.2f), b(128, 0.2f), c(128), d(128);
    const int blocks = 48000 * 10 / 128;
    const auto t0 = std::chrono::steady_clock::now();
    for (int i = 0; i < blocks; ++i)
    {
        for (int k = 0; k < 128; ++k) a[(size_t)k] = b[(size_t)k] = 0.3f * std::sin(0.05f * (float)(i * 128 + k));
        e->process(a.data(), b.data(), c.data(), d.data(), 128);
    }
    const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("CPU (PC): 10 s of audio in %.3f s = %.2f %% of one core, worst case (Possessed, every bend on)\n", sec, sec / 10.0 * 100.0);
}

int main()
{
    testTransparent();
    testWarble();
    testFlutter();
    testDropoutAndCollar();
    testDrag();
    testChewed();
    testPossessed();
    testAgeSaturate();
    testBendIdentity();
    testBendsMeasured();
    testPatch();
    testPrograms();
    testStress();
    testEngage();
    testCpu();
    std::printf(fails ? "\n%d FAILURES\n" : "\nALL DSP TESTS PASSED\n", fails);
    return fails ? 1 : 0;
}
