// The built plugin through its VST2 entry: keys that spring back, pads, silence before a key, value text.
//   plugin_test <groanz.dll>
#include "mpc_vst2_abi.h"
#include "../src/gz_params.h"
#include <windows.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>
typedef AEffect* (*EntryFn)(audioMasterCallback);
static int automated[kNumParams];
static VstIntPtr host(AEffect*, VstInt32 op, VstInt32 index, VstIntPtr, void*, float)
{
    if (op == audioMasterVersion) return 2400;
    if (op == audioMasterAutomate && index >= 0 && index < kNumParams) ++automated[index];
    return 0;
}
static int fails = 0;
static void check(bool ok, const char* text) { std::printf("%s %s\n", ok ? "ok  " : "FAIL", text); if (!ok) ++fails; }
int main(int, char** v)
{
    HMODULE h = LoadLibraryA(v[1]);
    EntryFn entry = (EntryFn)GetProcAddress(h, "VSTPluginMain");
    AEffect* e = entry(host);
    auto d = [&](VstInt32 o, VstInt32 x = 0, VstIntPtr y = 0, void* q = nullptr, float f = 0) { return e->dispatcher(e, o, x, y, q, f); };
    d(effOpen); d(effSetSampleRate, 0, 0, nullptr, 44100.f); d(effSetBlockSize, 0, 128); d(effMainsChanged, 0, 1);
    std::vector<float> z(128), l(128), r(128);
    float* in[2] = {z.data(), z.data()};
    float* out[2] = {l.data(), r.data()};
    double peak = 0;
    auto run = [&](double s) { peak = 0; for (int b = 0; b < (int)(s * 44100 / 128); ++b) { e->processReplacing(e, in, out, 128); for (float x : l) peak = std::fmax(peak, std::fabs(x)); } };
    auto midi = [&](int a, int b, int c) {
        static VstMidiEvent m; static VstEvents ev;
        std::memset(&m, 0, sizeof m); m.type = kVstMidiType; m.byteSize = sizeof m; m.midiData[0] = (char)a; m.midiData[1] = (char)b; m.midiData[2] = (char)c;
        std::memset(&ev, 0, sizeof ev); ev.numEvents = 1; ev.events[0] = (VstEvent*)&m; d(effProcessEvents, 0, 0, &ev);
    };
    auto eq = [&] { return (int)std::lround(e->getParameter(e, p_eq) * 15); };
    auto press = [&](int p) { e->setParameter(e, p, 1.f); run(0.02); };
    run(3); check(peak == 0, "silent before the first key, after loading");
    press(p_equp); check(eq() == 1 && e->getParameter(e, p_equp) == 0 && automated[p_equp] && automated[p_eq], "Next: equation 2, key springs back, host told");
    press(p_eqdn); press(p_eqdn); check(eq() == 15 && e->getParameter(e, p_eqdn) == 0, "Back twice from 2: wraps to 16");
    check(peak == 0, "equation keys make no sound");
    midi(0x90, 60, 100); run(2); check(peak > 0.05, "a key starts it");
    midi(0x80, 60, 0); run(2); check(peak > 0.05, "Hold: goes on after the key");
    check(automated[p_eye] > 3 && automated[p_eye] <= 2 * 15 + 2, "eyes report, at most 15 a second");
    press(p_stop); check(e->getParameter(e, p_stop) == 0, "Stop key springs back");
    run(2.5); run(0.5); check(peak == 0, "Stop: silence");
    midi(0x90, 60, 100); run(1); midi(0xB0, 123, 0); run(2.5); run(0.5); check(peak == 0, "all-notes-off (CC 123): silence");
    midi(0x90, 60, 100); run(1); midi(0xB0, 120, 0); run(2.5); run(0.5); check(peak == 0, "all-sound-off (CC 120): silence");
    e->setParameter(e, p_pads, 1.f); midi(0x90, 36 + 6, 100); run(0.1); check(eq() == 6, "Pads EQ: note 42 picks equation 7");
    // Discord report 2027-01-01: the sound the pads picked stayed after Pads EQ was switched off
    auto key = [&](int n) { midi(0x90, n, 100); run(0.1); midi(0x80, n, 0); run(0.05); };
    auto pads = [&](bool on) { e->setParameter(e, p_pads, on ? 1.f : 0.f); run(0.02); };
    pads(false); e->setParameter(e, p_hold, 0.f); e->setParameter(e, p_eq, 3 / 15.f); run(0.05);
    pads(true); key(40); key(47); check(eq() == 11, "Pads EQ: the last pad counts");
    pads(false); check(eq() == 3, "Pads EQ off: the equation from before the pads is back");
    key(40); check(eq() == 3, "Pads EQ off: pads leave the equation alone");
    pads(true); pads(false); check(eq() == 3, "Pads EQ on and off without a pad: nothing moves");
    pads(true); key(40); e->setParameter(e, p_eq, 9 / 15.f); run(0.05); pads(false); check(eq() == 9, "Equation knob after the pads: the knob's choice stays");
    pads(true); key(40); d(effSetProgram, 0, 5); run(0.1); check(eq() == 4 && e->getParameter(e, p_pads) == 0, "A preset after the pads: the preset's equation stays");
    const int shown[] = {p_rate, p_cut, p_lfor, p_dtime, p_rdec, p_fin, p_wrate, p_slew, p_eq, p_a0};
    for (int i : shown) { char name[128] = {0}, text[128] = {0}; d(effGetParamName, i, 0, name); d(effGetParamDisplay, i, 0, text); std::printf("     %-14s %s\n", name, text); }
    d(effMainsChanged, 0, 0); d(effClose);
    std::printf(fails ? "FAILED %d\n" : "all ok\n", fails);
    return fails;
}
