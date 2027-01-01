// Groanz - a one-voice drone box for the MPC, by GreasyCratez.
//
// Signal flow (gz_engine.h): equation oscillator (gz_equations.h) + white noise -> 12 dB low-pass with clipping in
// its loop -> delay with Reverse and Grit -> reverb with Freeze -> Out Level.
// Parameters and programs: tools/spec.py, tools/programs.py (they write gz_params.h).
//
// SPDX-License-Identifier: MIT
#include "mpc_plugin.h"
#include "gc_preset_report.h"
#include "gz_engine.h"

#include <memory>

namespace {

class Groanz : public mpc::Plugin {
public:
    Groanz() : mpc::Plugin(makeInfo()), eng_(new gz::Engine())
    {
        for (int i = 0; i < kNumParams; ++i) {
            const ParamDef& d = kParams[i];
            mpc::Param p;
            if (d.kind == 2) {
                std::vector<std::string> names(d.choices, d.choices + d.numChoices);
                p = mpc::choiceParam(d.id, d.name, names, (int)d.def);
            } else if (d.kind == 1) {
                p = mpc::intParam(d.id, d.name, (int)d.lo, (int)d.hi, (int)d.def, d.unit);
            } else {
                p = mpc::floatParam(d.id, d.name, d.lo, d.hi, d.def, d.unit, d.digits);
            }
            p.automatable = d.automate;
            addParam(p);
        }
        for (int k = 0; k < kNumPrograms; ++k)
            addProgram(kProgramNames[k], std::vector<float>(kPrograms[k], kPrograms[k] + kNumParams));
    }

    void prepare(double sampleRate, int) override { pull(); eng_->prepare(sampleRate); rate_ = sampleRate; settle_ = 0; }
    void reset() override { pull(); eng_->reset(); settle_ = 0; eqBefore_ = -1; }     // also after a preset or a project load

    void process(mpc::ProcessContext& ctx) override
    {
        keys();
        pull();
        padsOff();
        if (ctx.transport.valid && ctx.transport.tempoValid && ctx.transport.bpm > 1) eng_->bpm = (float)ctx.transport.bpm;
        eng_->transportPlaying = ctx.transport.valid && ctx.transport.playing && ctx.transport.ppqValid;
        if (eng_->transportPlaying) eng_->ppq = ctx.transport.ppqPos;
        float* left = ctx.outputs[0];
        float* right = ctx.outputs[1];
        int at = 0;
        for (int m = 0; m <= ctx.numMidiEvents; ++m) {
            const int until = m < ctx.numMidiEvents ? mpc::clamp(ctx.midi[m].sampleOffset, at, ctx.numFrames) : ctx.numFrames;
            if (until > at) eng_->process(left + at, right + at, until - at);
            at = until;
            if (m < ctx.numMidiEvents) handle(ctx.midi[m]);
        }
        eyes(ctx.numFrames);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char b[32];
        auto seconds = [&](float s) {
            if (s < 0.9995f) std::snprintf(b, sizeof(b), "%.0f ms", (double)(s * 1000.f));
            else std::snprintf(b, sizeof(b), "%.2f s", (double)s);
        };
        auto hertz = [&](float f) {
            if (f < 10.f) std::snprintf(b, sizeof(b), "%.2f Hz", (double)f);
            else if (f < 999.5f) std::snprintf(b, sizeof(b), "%.0f Hz", (double)f);
            else std::snprintf(b, sizeof(b), "%.1f kHz", (double)(f / 1000.f));
        };
        if (index == p_rate) hertz(gz::rateHz(v));
        else if (index == p_cut) hertz(gz::cutHz(v));
        else if (index == p_lfor) hertz(gz::lfoHz(v));
        else if (index == p_wrate) hertz(gz::wanderHz(v));
        else if (index == p_dtime) seconds(gz::delaySeconds(v));
        else if (index == p_rdec) seconds(gz::decaySeconds(v));
        else if (index == p_fin || index == p_fout) seconds(gz::fadeSeconds(v));
        else if (index == p_slew) seconds(gz::slewSeconds(v));
        else if (index == p_eye) { out = ""; return true; }
        else return false;
        out = b;
        return true;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Groanz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('G', 'r', 'o', 'n');
        i.version = 1010;
        i.isInstrument = true;
        i.numInputs = 0;
        i.numOutputs = 2;
        return i;
    }
    void pull()
    {
        for (int i = 0; i < kNumParams; ++i) eng_->target[i] = get(i);
    }
    // Pads EQ switched off: the equation from before the first pad comes back, unless it was changed some other way since.
    void padsOff()
    {
        if (eqBefore_ < 0 || getInt(p_pads) != 0) return;
        if (getInt(p_eq) == eqPicked_) {
            tell(p_eq, (float)eqBefore_);
            eng_->target[p_eq] = (float)eqBefore_;
        }
        eqBefore_ = -1;
    }
    void tell(int index, float v)
    {
        set(index, v);
        notifyHostParameterChanged(index);
    }
    // The one-shot keys: Equation Down / Up and Stop spring back.
    void keys()
    {
        const int step = (getInt(p_equp) != 0 ? 1 : 0) - (getInt(p_eqdn) != 0 ? 1 : 0);
        if (getInt(p_equp) != 0) tell(p_equp, 0.f);
        if (getInt(p_eqdn) != 0) tell(p_eqdn, 0.f);
        if (step != 0) tell(p_eq, (float)((getInt(p_eq) + step + gz::kNumEq) % gz::kNumEq));
        if (getInt(p_stop) != 0) {
            eng_->stop();
            tell(p_stop, 0.f);
        }
    }
    // The figure's eyes: brightness follows the LFO, frame 8 is the frozen stare. At most 15 reports a second and
    // none in the first two seconds after a load.
    void eyes(int frames)
    {
        if (settle_ < (int)(rate_ * 2.0)) { settle_ += frames; return; }
        since_ += frames;
        if (since_ < (int)(rate_ / 15.0)) return;
        since_ = 0;
        int want = 0;
        if (getInt(p_frz) != 0) want = 8;
        else if (eng_->running()) want = 1 + mpc::clamp((int)(eng_->lfo() * 6.999f), 0, 6);
        if (want != getInt(p_eye)) tell(p_eye, (float)want);
    }
    void handle(const mpc::MidiEvent& e)
    {
        if (e.isNoteOn()) {
            eng_->noteOn(e.note(), e.velocity() / 127.f);
            if (eng_->padPicked >= 0) {
                if (eqBefore_ < 0 || getInt(p_eq) != eqPicked_) eqBefore_ = getInt(p_eq);   // first pad, or chosen by hand since
                eqPicked_ = eng_->padPicked;
                tell(p_eq, (float)eng_->padPicked);
                eng_->padPicked = -1;
            }
        } else if (e.isNoteOff()) {
            eng_->noteOff(e.note());
        } else if (e.isController()) {
            if (e.controller() == 1) eng_->wheel = e.controllerValue() / 127.f;
            else if (e.controller() == 64) eng_->sustain(e.controllerValue() >= 64);
            else if (e.isAllNotesOff()) eng_->stop();
        }
    }

    std::unique_ptr<gz::Engine> eng_;
    double rate_ = 44100.0;
    int settle_ = 0, since_ = 0;
    int eqBefore_ = -1, eqPicked_ = -1;    // the equation before the pads took over, and the pads' last pick
};

} // namespace

GC_PLUGIN_ENTRY(Groanz)
