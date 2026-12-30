// C interface to the engine, for tests/test.py (ctypes).
#include "../src/gz_engine.h"
#include "mpc_plugin.h"
#include <vector>
#define X extern "C" __declspec(dllexport)
X void* gz_new(double sr) { auto* e = new gz::Engine(); e->prepare(sr); return e; }
X void gz_del(void* e) { delete (gz::Engine*)e; }
X int gz_index(const char* id) { for (int i = 0; i < kNumParams; ++i) if (!std::strcmp(kParams[i].id, id)) return i; return -1; }
X void gz_set(void* e, int i, float v) { ((gz::Engine*)e)->target[i] = v; }
X void gz_program(void* e, int k) { auto* g = (gz::Engine*)e; for (int i = 0; i < kNumParams; ++i) g->target[i] = kPrograms[k][i]; }
X void gz_trim(void* e, int eq, float v) { ((gz::Engine*)e)->trim[eq] = v; }
X void gz_reset(void* e) { ((gz::Engine*)e)->reset(); }
X void gz_on(void* e, int n, float v) { ((gz::Engine*)e)->noteOn(n, v); }
X void gz_off(void* e, int n) { ((gz::Engine*)e)->noteOff(n); }
X void gz_ctl(void* e, int what, float v)
{
    auto* g = (gz::Engine*)e;
    if (what == 0) g->wheel = v; else if (what == 1) g->sustain(v > 0.5f); else if (what == 2) g->stop();
    else if (what == 3) g->bpm = v; else if (what == 4) g->transportPlaying = v > 0.5f; else g->ppq = v;
}
X void gz_run(void* e, float* l, float* r, int n) { mpc::ScopedDenormalsOff off; ((gz::Engine*)e)->process(l, r, n); }
X float gz_peek(void* e, int what)
{
    auto* g = (gz::Engine*)e;
    switch (what) {
    case 0: return g->running() ? 1.f : 0.f;
    case 1: return g->lfo();
    case 2: return (float)g->aValue(0);
    case 3: return (float)g->aValue(1);
    case 4: return (float)g->aValue(2);
    case 5: return g->rateNow();
    case 6: return g->cutNow();
    case 7: return g->delayNow();
    default: return g->target[p_eq];
    }
}
X int gz_eq(int eq, uint32_t t, int a, int b, int c) { return (int)gz::equation(eq, t, (uint32_t)a, (uint32_t)b, (uint32_t)c); }
// The period in counter ticks of one setting (0: none found up to 2^21).
X int gz_period(int eq, int a, int b, int c)
{
    const uint32_t N = 1u << 21, W = 1u << 17;
    std::vector<uint8_t> v(N + W);
    for (uint32_t t = 0; t < N + W; ++t) v[t] = (uint8_t)gz::equation(eq, t, (uint32_t)a, (uint32_t)b, (uint32_t)c);
    for (uint32_t p = 1; p <= N; ++p)
        if (std::memcmp(v.data(), v.data() + p, W) == 0) return (int)p;
    return 0;
}
// Every setting on a 16 x 16 x 16 grid of A0..A2 (0, 17 .. 255), 32 windows of 512 ticks across the first 2^20.
// dead: share of settings that stay (nearly) constant in every window; flat: share of all windows that are constant.
X void gz_scan(int eq, double* dead, double* flat)
{
    int nd = 0, nf = 0, nw = 0;
    for (int a = 0; a < 256; a += 17)
        for (int b = 0; b < 256; b += 17)
            for (int c = 0; c < 256; c += 17) {
                bool alive = false;
                for (int w = 0; w < 32; ++w) {
                    const uint32_t start = (uint32_t)w * 32768u + (uint32_t)w * 97u;
                    int lo = 255, hi = 0;
                    for (uint32_t t = start; t < start + 512u; ++t) {
                        const int x = (int)gz::equation(eq, t, (uint32_t)a, (uint32_t)b, (uint32_t)c);
                        lo = x < lo ? x : lo;
                        hi = x > hi ? x : hi;
                    }
                    ++nw;
                    if (hi - lo < 4) ++nf; else if (hi - lo >= 8) alive = true;
                }
                if (!alive) ++nd;
            }
    *dead = nd / 4096.0;
    *flat = (double)nf / nw;
}
