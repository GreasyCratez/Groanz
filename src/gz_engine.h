// Groanz engine: one drone voice.
//
//   equation oscillator (counter t, three knobs, low 8 bits, held at the Sample Rate) --Osc Level--+
//   white noise ---------------------------------------------------------------------Noise Level--+--> gate
//     (the two sources then pass a 12 dB high-pass at 28 Hz: patterns have much energy that nobody can hear)
//     --> 12 dB low-pass with clipping in its loop (Cut, Rez; the LFO and the wheel move Cut)
//     --> delay (forward / reverse blend, Grit inside the loop, limited feedback)
//     --> reverb (Freeze holds the tail; Width spreads it left and right) --> Out Level --> soft clip
//
// With Hold off, the engine goes idle once the keys are up and every tail has died, until the next key.
//
// No allocation after construction. Everything random comes from a counter or from the Seed, so it repeats.
//
// SPDX-License-Identifier: MIT
#pragma once
#include "gz_equations.h"
#include "gz_params.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace gz {

constexpr int kCtl = 16;                    // samples between control updates
constexpr int kDelaySize = 1 << 19;         // per channel; 2 s of delay and twice that for reverse, at 96 kHz
constexpr int kDelayMask = kDelaySize - 1;
constexpr int kLines = 8;
constexpr int kLineMax = 1 << 13;
constexpr float kPi = 3.14159265358979f;
constexpr float kSourceHpHz = 28.f;
constexpr int kWindow = 1024;               // table of sin^2 over half a turn, for the reverse heads
constexpr float kQuiet = 6e-6f;             // below -100 dBFS at the output, whatever the Level knob
constexpr float kSide = 0.6f;               // reverb side at Width 100 (mono sum then loses under 3 dB)
constexpr int kPadFirst = 36;               // pads pick the equation: notes 36..51

// Level of each equation, so that all 16 come out alike (measured through the default patch, tests/test.py trim).
static const float kTrim[kNumEq] = {
    1.138f, 1.436f, 0.738f, 0.594f, 1.113f, 1.287f, 0.941f, 1.248f,
    1.139f, 0.943f, 1.885f, 0.882f, 0.777f, 0.832f, 0.560f, 0.774f,
};

inline float clampf(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }

// knob laws (also used for the value text)
inline float rateHz(float v) { return 250.f * std::pow(176.4f, v * 0.01f); }
inline float cutHz(float v) { return 30.f * std::pow(533.3333f, v * 0.01f); }
inline float lfoHz(float v) { return 0.02f * std::pow(1500.f, v * 0.01f); }
inline float delaySeconds(float v) { return 0.02f * std::pow(50.f, v * 0.01f); }
inline float decaySeconds(float v) { return 0.3f * std::pow(66.6667f, v * 0.01f); }
inline float fadeSeconds(float v) { return 0.005f * std::pow(2000.f, v * 0.01f); }
inline float wanderHz(float v) { return 0.02f * std::pow(200.f, v * 0.01f); }
inline float slewSeconds(float v) { return 2.f * v * v * 1e-4f; }

// beats per LFO cycle and per delay, for the sync lists
static const float kLfoBeats[8] = {0, 16, 8, 4, 2, 1, 0.5f, 0.25f};
static const float kDelayBeats[9] = {0, 0.25f, 1.f / 3.f, 0.5f, 0.75f, 2.f / 3.f, 1.f, 1.5f, 2.f};

inline float softClip(float x)
{
    const float a = std::fabs(x);
    if (a <= 0.7f) return x;
    const float u = (a - 0.7f) / 0.3f;
    const float y = 0.7f + 0.3f * (u / (1.f + u));
    return x < 0 ? -y : y;
}

inline float unit(uint32_t x) { return (float)(hash32(x) >> 8) * (1.f / 16777216.f); }

class Engine {
public:
    float target[kNumParams];
    float bpm = 120.f, wheel = 0.f;
    bool transportPlaying = false;
    double ppq = 0.0;

    Engine()
    {
        for (int i = 0; i < kNumParams; ++i) target[i] = kParams[i].def;
        for (auto& d : dl_) d.assign(kDelaySize, 0.f);
        for (auto& l : line_) l.assign(kLineMax, 0.f);
        for (auto& a : ap_) a.assign(1024, 0.f);
        for (int i = 0; i <= kWindow; ++i) {
            const float s = std::sin(kPi * (float)i / (float)kWindow);
            win_[i] = s * s;
        }
        std::memcpy(trim, kTrim, sizeof(trim));
        prepare(44100.0);
    }

    void prepare(double sr)
    {
        sr_ = (float)clampf((float)sr, 8000.f, 96000.f);
        static const int base[kLines] = {1433, 1601, 1867, 2053, 2251, 2399, 2617, 2797};
        for (int i = 0; i < kLines; ++i) len_[i] = std::min(kLineMax - 1, (int)((float)base[i] * sr_ / 48000.f));
        static const int ab[4] = {142, 379, 167, 431};
        for (int i = 0; i < 4; ++i) apLen_[i] = std::min(1023, (int)((float)ab[i] * sr_ / 48000.f));
        {   // source high-pass (Butterworth, trapezoidal state-variable form)
            const float g = std::tan(kPi * kSourceHpHz / sr_);
            const float k = 1.41421356f;
            hpA_[0] = 1.f / (1.f + g * (g + k));
            hpA_[1] = g * hpA_[0];
            hpA_[2] = g * hpA_[1];
            hpK_ = k;
        }
        reset();
    }

    // Back to the state after loading: silent until a key.
    void reset()
    {
        running_ = stopping_ = idle_ = false;
        held_ = 0;
        sustain_ = false;
        outGate_ = 0.f;
        srcGate_ = 0.f;
        clearSound();
        restartClock();
        noise_ = 0x1234567u;
        stopWas_ = target[p_stop] > 0.5f;
        first_ = true;
        ctl_ = 0;
    }

    void noteOn(int note, float velocity)
    {
        int keyNote = note;
        if (target[p_pads] > 0.5f && note >= kPadFirst && note < kPadFirst + kNumEq) {
            target[p_eq] = (float)(note - kPadFirst);
            padPicked = note - kPadFirst;
            keyNote = 60;
        }
        remove(note);
        if (held_ == kHeld) { std::memmove(notes_, notes_ + 1, sizeof(int) * (kHeld - 1)); std::memmove(keys_, keys_ + 1, sizeof(int) * (kHeld - 1)); --held_; }
        notes_[held_] = note;
        keys_[held_] = keyNote;
        ++held_;
        keyNote_ = keyNote;
        vel_ = clampf(velocity, 0.f, 1.f);
        if (!running_) {
            clearSound();
            // after going idle the pattern carries on where it was, unless Restart On Key is on
            if (!idle_ || target[p_rstk] > 0.5f) restartClock();
            idle_ = false;
            dirty_ = true;
            running_ = true;
            outGate_ = 1.f;
            velNow_ = velGain();
            first_ = true;
            ctl_ = 0;
        } else if (target[p_rstk] > 0.5f) {
            restartClock();
        }
        stopping_ = false;
    }

    void noteOff(int note)
    {
        remove(note);
        if (held_ > 0) keyNote_ = keys_[held_ - 1];
    }

    void sustain(bool down) { sustain_ = down; }

    // Stop key and all-notes-off: everything fades out, tails and frozen reverb included.
    void stop()
    {
        held_ = 0;
        sustain_ = false;
        if (running_) stopping_ = true;
    }

    bool running() const { return running_; }
    bool stopping() const { return stopping_; }
    float lfo() const { return lfo_; }
    int aValue(int i) const { return a_[i]; }
    float rateNow() const { return rate_; }
    float cutNow() const { return cut_; }
    float delayNow() const { return dcur_ / sr_; }
    int padPicked = -1;
    float trim[kNumEq];             // copy of kTrim (tools/level.py calibrates it)

    void process(float* left, float* right, int n)
    {
        const bool stopNow = target[p_stop] > 0.5f;
        if (stopNow && !stopWas_) stop();
        stopWas_ = stopNow;
        if (!running_) {
            std::memset(left, 0, sizeof(float) * (size_t)n);
            std::memset(right, 0, sizeof(float) * (size_t)n);
            return;
        }
        for (int i = 0; i < n; ++i) {
            if (ctl_ == 0) control();
            ctl_ = (ctl_ + 1) % kCtl;
            sample(left[i], right[i]);
            if (!running_) {
                std::memset(left + i + 1, 0, sizeof(float) * (size_t)(n - i - 1));
                std::memset(right + i + 1, 0, sizeof(float) * (size_t)(n - i - 1));
                return;
            }
        }
    }

private:
    static constexpr int kHeld = 16;

    struct Osc {
        uint32_t t = 0;
        float frac = 0.f, cur = 0.f;
    };
    struct Svf {
        float ic1 = 0.f, ic2 = 0.f, bp = 0.f;
    };
    struct Hp {
        float ic1 = 0.f, ic2 = 0.f;
    };

    void remove(int note)
    {
        for (int i = 0; i < held_; ++i)
            if (notes_[i] == note) {
                for (int j = i; j + 1 < held_; ++j) { notes_[j] = notes_[j + 1]; keys_[j] = keys_[j + 1]; }
                --held_;
                return;
            }
    }

    void clearSound()
    {
        filled_ = 0;
        wpos_ = 0;
        for (auto& l : line_) std::fill(l.begin(), l.end(), 0.f);
        for (auto& a : ap_) std::fill(a.begin(), a.end(), 0.f);
        std::memset(lp_, 0, sizeof(lp_));
        std::memset(lpos_, 0, sizeof(lpos_));
        std::memset(apos_, 0, sizeof(apos_));
        for (auto& f : svf_) f = Svf();
        for (auto& h : hp_) h = Hp();
        quiet_ = 0;
        prevIn_[0] = prevIn_[1] = 0.f;
        hold_[0] = hold_[1] = 0.f;
        holdPh_ = 1.f;
        rph_ = 0.f;
        roff_[0] = 0.f;
        roff_[1] = 0.f;
        srcGate_ = 0.f;
    }

    void restartClock()
    {
        for (auto& o : osc_) { o.t = 0; o.frac = 0.f; }
        lfoX_ = 0.0;
        wanderX_ = 0.0;
        dirty_ = true;
    }

    float velGain() const { return 1.f - target[p_vel] * 0.01f * (1.f - vel_); }

    float lfoShape(int wave, double x) const
    {
        const double fl = std::floor(x);
        const float p = (float)(x - fl);
        const uint32_t k = (uint32_t)(int64_t)fl;
        const uint32_t seed = (uint32_t)target[p_seed] * 7919u;
        switch (wave) {
        case 0: return p;
        case 1: return 1.f - p;
        case 2: return p < 0.5f ? 1.f : 0.f;
        case 3: return p < 0.5f ? p * 2.f : 2.f - p * 2.f;
        case 4: return 0.5f - 0.5f * std::cos(2.f * kPi * p);
        case 5: {   // a triangle whose own speed rises and falls every eight cycles
            const double y = x + 0.95 * std::sin(x * (2.0 * 3.141592653589793 / 8.0));
            const float q = (float)(y - std::floor(y));
            return q < 0.5f ? q * 2.f : 2.f - q * 2.f;
        }
        case 6: return unit(seed + k * 3u);
        default: {
            const float a = unit(seed + k * 3u + 1u), b = unit(seed + (k + 1u) * 3u + 1u);
            return a + (b - a) * p;
        }
        }
    }

    float wanderValue(int which) const
    {
        const double x = wanderX_ + which * 0.37;
        const double fl = std::floor(x);
        const float p = (float)(x - fl);
        const uint32_t k = (uint32_t)(int64_t)fl;
        const uint32_t seed = (uint32_t)target[p_seed] * 1009u + (uint32_t)which * 100003u;
        const float a = unit(seed + k), b = unit(seed + k + 1u);
        const float s = 0.5f - 0.5f * std::cos(kPi * p);
        return (a + (b - a) * s) * 2.f - 1.f;
    }

    void control()
    {
        const float dt = (float)kCtl / sr_;
        const float* t = target;
        const bool first = first_;
        first_ = false;

        // LFO
        const int sync = (int)(t[p_lfos] + 0.5f);
        const int wave = (int)(t[p_lfow] + 0.5f);
        if (sync > 0 && sync < 8) {
            if (transportPlaying) lfoX_ = ppq / kLfoBeats[sync];
            else lfoX_ += dt * bpm / 60.f / kLfoBeats[sync];
        } else {
            lfoX_ += first ? 0.0 : (double)(dt * lfoHz(t[p_lfor]));
        }
        lfo_ = lfoShape(wave, lfoX_);
        ppq += transportPlaying ? (double)(dt * bpm / 60.f) : 0.0;

        // A0..A2: slew, then the seeded walk
        wanderX_ += dt * wanderHz(t[p_wrate]);
        const float ts = slewSeconds(t[p_slew]);
        const float slew = (first || ts <= 0.f) ? 1.f : 1.f - std::exp(-dt / ts);
        const float wand = t[p_wand] * 0.01f;
        for (int i = 0; i < 3; ++i) {
            as_[i] += (t[p_a0 + i] - as_[i]) * slew;
            const float v = as_[i] + (wand > 0.f ? wand * 96.f * wanderValue(i) : 0.f);
            const int q = (int)(clampf(v, 0.f, 255.f) + 0.5f);
            if (q != a_[i]) { a_[i] = q; dirty_ = true; }
        }
        const int eq = (int)clampf(t[p_eq] + 0.5f, 0.f, (float)(kNumEq - 1));
        if (eq != eq_) { eq_ = eq; dirty_ = true; }

        // sample rate
        float r = rateHz(t[p_rate]);
        if (t[p_ktrk] > 0.5f) r *= std::pow(2.f, (float)(keyNote_ - 60) / 12.f);
        rate_ = clampf(r, 100.f, 44100.f);
        width_ = t[p_width] * 0.01f;
        inc_[0] = rate_ / sr_;
        inc_[1] = rate_ * (1.f + 0.012f * width_) / sr_;

        // cutoff
        const float oct = t[p_mod] * 0.01f * 5.f * lfo_ + wheel * t[p_whl] * 0.01f * 5.f;
        const float want = std::log2(clampf(cutHz(t[p_cut]) * std::pow(2.f, oct), 30.f, std::min(16000.f, sr_ * 0.45f)));
        logCut_ = first ? want : logCut_ + (want - logCut_) * (1.f - std::exp(-dt / 0.004f));
        cut_ = std::pow(2.f, logCut_);
        const float g = std::tan(kPi * cut_ / (2.f * sr_));
        gStep_ = first ? 0.f : (g - g_) / (float)kCtl;
        if (first) g_ = g;
        const float rz = t[p_rez] * 0.01f;
        const float k = rz < 0.9f ? 1.7f * std::pow(1.f - rz / 0.9f, 1.2f) : -1.4f * (rz - 0.9f);
        k_ = first ? k : k_ + (k - k_) * 0.2f;

        // delay
        const int ds = (int)(t[p_dsync] + 0.5f);
        float sec = (ds > 0 && ds < 9) ? kDelayBeats[ds] * 60.f / clampf(bpm, 30.f, 300.f) : delaySeconds(t[p_dtime]);
        sec *= 1.f + 0.25f * t[p_lfot] * 0.01f * (lfo_ * 2.f - 1.f);
        dtgt_ = clampf(sec, 0.01f, 2.0f) * sr_;
        if (first) dcur_ = dtgt_;

        // reverb
        const float T = decaySeconds(t[p_rdec]);
        const float fzWant = t[p_frz] > 0.5f ? 1.f : 0.f;
        fz_ = first ? fzWant : clampf(fz_ + (fzWant > 0.5f ? dt : -dt) / 0.12f, 0.f, 1.f);
        for (int i = 0; i < kLines; ++i) {
            const float gn = std::pow(10.f, -3.f * (float)len_[i] / (T * sr_));
            const float want = fz_ >= 1.f ? 1.f : gn + (1.f - gn) * fz_;
            fb_[i] = first ? want : fb_[i] + (want - fb_[i]) * 0.03f;
            if (want >= 1.f && fb_[i] > 0.9999f) fb_[i] = 1.f;      // exactly lossless
        }
        const float damp = 1.f - std::exp(-2.f * kPi * 5200.f / sr_);
        damp_ = fz_ >= 1.f ? 1.f : damp + (1.f - damp) * fz_;

        // gains
        const float vol = t[p_vol] * 0.01f;
        const float osc = t[p_osc] * 0.01f, nz = t[p_noise] * 0.01f;
        tgt_[0] = vol * vol * 1.5f;
        tgt_[1] = osc * osc * trim[eq_];
        tgt_[2] = nz * nz * 0.6f;
        tgt_[3] = t[p_dmix] * 0.01f;
        tgt_[4] = t[p_dfbk] * 0.01f;
        tgt_[5] = t[p_rvs] * 0.01f;
        tgt_[6] = t[p_grit] * 0.01f;
        tgt_[7] = t[p_rlev] * 0.01f;
        const float side = kSide * width_;
        const float norm = 1.f / std::sqrt(1.f + side * side);     // same level at every Width
        tgt_[8] = norm;
        tgt_[9] = side * norm;
        if (first) std::memcpy(cur_, tgt_, sizeof(cur_));

        // fades and Grit's step count
        if (t[p_fin] != finSeen_ || sr_ != finSr_) { finSeen_ = t[p_fin]; finSr_ = sr_; finStep_ = 1.f / (fadeSeconds(finSeen_) * sr_); }
        if (t[p_fout] != foutSeen_ || sr_ != foutSr_) {
            foutSeen_ = t[p_fout];
            foutSr_ = sr_;
            const float sec = fadeSeconds(foutSeen_);
            foutStep_ = 1.f / (sec * sr_);
            stopStep_ = 1.f / (clampf(sec, 0.03f, 2.f) * sr_);
        }
        steps_ = std::pow(2.f, 9.f - 6.f * cur_[6]);

        if (dirty_) {
            dirty_ = false;
            for (auto& o : osc_) o.cur = value(o.t);
        }
    }

    float value(uint32_t t) const
    {
        return ((float)equation(eq_, t, (uint32_t)a_[0], (uint32_t)a_[1], (uint32_t)a_[2]) - 127.5f) * (1.f / 128.f);
    }

    // One output sample of the counter: the average of what it held during that time.
    float run(Osc& o, float inc)
    {
        float left = inc, acc = 0.f;
        while (o.frac + left >= 1.f) {
            const float part = 1.f - o.frac;
            acc += o.cur * part;
            left -= part;
            o.frac = 0.f;
            o.cur = value(++o.t);
        }
        acc += o.cur * left;
        o.frac += left;
        return acc / inc;
    }

    float highpass(Hp& h, float x) const
    {
        const float v3 = x - h.ic2;
        const float v1 = hpA_[0] * h.ic1 + hpA_[1] * v3;
        const float v2 = h.ic2 + hpA_[1] * h.ic1 + hpA_[2] * v3;
        h.ic1 = 2.f * v1 - h.ic1;
        h.ic2 = 2.f * v2 - h.ic2;
        return x - hpK_ * v1 - v2;
    }

    // 12 dB low-pass, run twice per sample. The damping grows with the level in the loop, which clips and bounds it.
    float filter(Svf& f, float& prev, float x, float g)
    {
        float out = 0.f;
        const float mid = 0.5f * (prev + x);
        prev = x;
        const float in[2] = {mid, x};
        for (int i = 0; i < 2; ++i) {
            const float k = k_ + 0.45f * std::min(f.bp * f.bp, 16.f);
            const float v3 = in[i] - f.ic2;
            const float v1 = (f.ic1 + g * v3) / (1.f + g * (g + k));
            const float v2 = f.ic2 + g * v1;
            f.ic1 = clampf(2.f * v1 - f.ic1, -4.f, 4.f);
            f.ic2 = clampf(2.f * v2 - f.ic2, -4.f, 4.f);
            f.bp = v1;
            out += 0.5f * v2;
        }
        return softClip(out);
    }

    float tap(int ch, float off) const
    {
        if (off >= (float)filled_ - 1.f) return 0.f;
        const float p = (float)wpos_ - off + (float)kDelaySize;
        const int i = (int)p;
        // (float)i loses nothing: p stays below 2^20
        const float fr = p - (float)i;
        const float a = dl_[ch][(size_t)(i & kDelayMask)], b = dl_[ch][(size_t)((i + 1) & kDelayMask)];
        return a + (b - a) * fr;
    }

    void sample(float& outL, float& outR)
    {
        for (int i = 0; i < kGains; ++i) cur_[i] += (tgt_[i] - cur_[i]) * 0.004f;
        const float vol = cur_[0], osc = cur_[1], nz = cur_[2], dmix = cur_[3], fbk = cur_[4], rvs = cur_[5],
                    grit = cur_[6], rlev = cur_[7];

        // gate
        const bool on = !stopping_ && (held_ > 0 || sustain_ || target[p_hold] > 0.5f);
        if (on) srcGate_ = std::min(1.f, srcGate_ + finStep_);
        else srcGate_ = std::max(0.f, srcGate_ - foutStep_);
        velNow_ += (velGain() - velNow_) * 0.004f;
        if (stopping_) {
            outGate_ -= stopStep_;
            if (outGate_ <= 0.f) {
                outGate_ = 0.f;
                running_ = stopping_ = false;
                clearSound();
                outL = outR = 0.f;
                return;
            }
        } else if (outGate_ < 1.f) {
            outGate_ = std::min(1.f, outGate_ + 1.f / (0.02f * sr_));
        }

        // source
        noise_ ^= noise_ << 13;
        noise_ ^= noise_ >> 17;
        noise_ ^= noise_ << 5;
        const float white = (float)(int32_t)noise_ * (1.f / 2147483648.f);
        const float gate = srcGate_ * srcGate_ * velNow_;
        const float a = run(osc_[0], inc_[0]);
        // (the gate sits after the filter, so that a singing filter also ends with the key)
        const float b = run(osc_[1], inc_[1]);
        const float seedNoise = white * (nz + 0.00005f);     // the tiny part starts self-oscillation
        const float inL = highpass(hp_[0], a * osc + seedNoise);
        const float inR = highpass(hp_[1], (a + (b - a) * width_) * osc + seedNoise);

        // filter
        g_ += gStep_;
        const float fl = filter(svf_[0], prevIn_[0], inL, g_) * gate;
        const float fr = filter(svf_[1], prevIn_[1], inR, g_) * gate;

        // delay
        // a tape-like glide: the echo bends by at most about an octave on its way to the new time
        dcur_ += clampf((dtgt_ - dcur_) * (1.f / (0.06f * sr_)), -0.5f, 0.5f);
        const float len = std::max(64.f, dcur_);
        float wet[2] = {tap(0, len), tap(1, len)};
        {   // reverse: two heads running backwards, each silent when it jumps
            const float before = rph_;
            rph_ += 1.f / len;
            roff_[0] += 2.f;
            roff_[1] += 2.f;
            if (before < 0.5f && rph_ >= 0.5f) roff_[1] = 0.f;
            if (rph_ >= 1.f) { rph_ -= 1.f; roff_[0] = 0.f; }
            if (rvs > 0.0005f) {
                const float at = rph_ * (float)kWindow;
                const int n = std::min(kWindow - 1, std::max(0, (int)at));
                const float w0 = win_[n] + (win_[n + 1] - win_[n]) * (at - (float)n), w1 = 1.f - w0;
                for (int c = 0; c < 2; ++c) {
                    const float r = tap(c, roff_[0] + 1.f) * w0 + tap(c, roff_[1] + 1.f) * w1;
                    wet[c] += (r - wet[c]) * rvs;
                }
            }
        }
        if (grit > 0.0005f) {   // fewer bits, a slower clock and overdrive
            holdPh_ += 1.f / (1.f + grit * grit * 9.f * sr_ / 48000.f);
            if (holdPh_ >= 1.f) {
                holdPh_ -= std::floor(holdPh_);
                for (int c = 0; c < 2; ++c) {
                    const float d = softClip(wet[c] * (1.f + 2.5f * grit));
                    hold_[c] = std::floor(d * steps_ + 0.5f) / steps_ / (1.f + 1.2f * grit);
                }
            }
            for (int c = 0; c < 2; ++c) wet[c] += (hold_[c] - wet[c]) * std::min(1.f, grit * 4.f);
        }
        const float dry[2] = {fl, fr};
        for (int c = 0; c < 2; ++c) dl_[c][(size_t)(wpos_ & kDelayMask)] = softClip(dry[c] + wet[c] * fbk) + 1e-20f;
        wpos_ = (wpos_ + 1) & kDelayMask;
        if (filled_ < kDelaySize - 2) ++filled_;
        const float dL = fl + wet[0] * dmix, dR = fr + wet[1] * dmix;

        // reverb
        float rin[2] = {dL * (1.f - fz_), dR * (1.f - fz_)};
        for (int i = 0; i < 4; ++i) {   // two all-passes per side
            float& x = rin[i / 2];
            float& z = ap_[i][(size_t)apos_[i]];
            const float y = z - 0.6f * x;
            z = x + 0.6f * y;
            x = y;
            if (++apos_[i] >= apLen_[i]) apos_[i] = 0;
        }
        float written = 0.f;
        float v[kLines];
        for (int i = 0; i < kLines; ++i) {
            const float x = line_[i][(size_t)lpos_[i]];
            lp_[i] += damp_ * (x - lp_[i]);
            v[i] = damp_ >= 1.f ? x : lp_[i];
        }
        float wl = 0.5f * (v[0] - v[2] + v[4] - v[6]);
        float wr = 0.5f * (v[1] - v[3] + v[5] - v[7]);
        for (int i = 0; i < kLines; ++i) v[i] *= fb_[i];
        for (int h = 1; h < kLines; h <<= 1)
            for (int i = 0; i < kLines; i += h << 1)
                for (int j = i; j < i + h; ++j) {
                    const float p = v[j], q = v[j + h];
                    v[j] = p + q;
                    v[j + h] = p - q;
                }
        for (int i = 0; i < kLines; ++i) {
            float y = v[i] * 0.35355339059327f + rin[i & 1] * 0.25f;
            written = std::max(written, std::fabs(y));
            line_[i][(size_t)lpos_[i]] = y;
            if (++lpos_[i] >= len_[i]) lpos_[i] = 0;
        }
        // the two halves of the lines are unrelated: their sum is the middle, their difference the sides
        const float mid = (wl + wr) * (0.70710678f * cur_[8]), sides = (wl - wr) * (0.70710678f * cur_[9]);
        const float sumL = dL + (mid + sides) * rlev, sumR = dR + (mid - sides) * rlev;

        const float out = vol * outGate_;
        outL = softClip(sumL * out);
        outR = softClip(sumR * out);

        // idle: nothing asks for sound, and neither the output nor any memory holds some for long enough
        const float loudest = std::max(written, std::max(std::fabs(sumL), std::fabs(sumR)));
        const float kept = std::max(std::fabs(dl_[0][(size_t)((wpos_ - 1) & kDelayMask)]),
                                    std::fabs(dl_[1][(size_t)((wpos_ - 1) & kDelayMask)]));
        if (on || srcGate_ > 0.f || fz_ > 0.f || std::max(loudest, kept) > kQuiet) {
            quiet_ = 0;
        } else if (++quiet_ > (int)(sr_ + 2.f * len)) {     // a second, and every echo, forward or reversed
            running_ = stopping_ = false;
            idle_ = true;
            clearSound();
        }
    }

    float sr_ = 44100.f;
    bool running_ = false, stopping_ = false, sustain_ = false, stopWas_ = false, first_ = true, dirty_ = true;
    int ctl_ = 0, held_ = 0, notes_[kHeld] = {}, keys_[kHeld] = {}, keyNote_ = 60;
    float vel_ = 1.f, velNow_ = 1.f, outGate_ = 0.f, srcGate_ = 0.f, foutSeen_ = -1.f, foutSr_ = 0.f, finSeen_ = -1.f, finSr_ = 0.f;
    float finStep_ = 0.001f, foutStep_ = 0.001f, stopStep_ = 0.001f, steps_ = 512.f;
    bool idle_ = false;
    int quiet_ = 0;
    float hpA_[3] = {}, hpK_ = 1.f, win_[kWindow + 1] = {};
    Hp hp_[2];
    Osc osc_[2];
    float inc_[2] = {0.2f, 0.2f}, rate_ = 8000.f, width_ = 0.f;
    int eq_ = 0, a_[3] = {};
    float as_[3] = {};
    uint32_t noise_ = 1;
    double lfoX_ = 0.0, wanderX_ = 0.0;
    float lfo_ = 0.f, logCut_ = 10.f, cut_ = 1000.f, g_ = 0.1f, gStep_ = 0.f, k_ = 1.f;
    Svf svf_[2];
    float prevIn_[2] = {};
    std::vector<float> dl_[2], line_[kLines], ap_[4];
    int wpos_ = 0, filled_ = 0, len_[kLines] = {}, lpos_[kLines] = {}, apLen_[4] = {}, apos_[4] = {};
    float dcur_ = 4410.f, dtgt_ = 4410.f, rph_ = 0.f, roff_[2] = {}, hold_[2] = {}, holdPh_ = 1.f;
    float fz_ = 0.f, damp_ = 0.5f, fb_[kLines] = {}, lp_[kLines] = {};
    static constexpr int kGains = 10;
    float tgt_[kGains] = {}, cur_[kGains] = {};
};

} // namespace gz
