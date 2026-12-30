// The 16 equations of Groanz. Each takes the counter t and the three knobs a, b, c (0..255) and returns 8 bits.
// All are written for Groanz, ordered tame to wild. Integer maths only, no divide by zero is possible.
//
// SPDX-License-Identifier: MIT
#pragma once
#include <cstdint>

namespace gz {

constexpr int kNumEq = 16;

static const char* const kEqNames[kNumEq] = {"Twin Saw", "Hollow Organ", "Pulse Sweep", "Fold Bell",
    "Two Clocks", "Ladder", "Old Tune", "Plucks", "Thump", "Cross Beat", "Box Kit", "Lattice", "Weave",
    "Square Law", "Runaway", "Static"};

inline uint32_t tri8(uint32_t x) { return (x & 256u) ? 255u - (x & 255u) : (x & 255u); }

inline uint32_t hash32(uint32_t x)
{
    x *= 0x9E3779B1u;
    x ^= x >> 15;
    x *= 0x85EBCA77u;
    x ^= x >> 13;
    return x;
}

inline uint32_t equation(int eq, uint32_t t, uint32_t a, uint32_t b, uint32_t c)
{
    switch (eq) {
    case 0: {   // Twin Saw. a: beat speed, b: how often the bits flip, c: which bits flip
        const uint32_t s1 = (t * 2u) & 255u, s2 = ((t * (513u + (a >> 3))) >> 8) & 255u;
        const uint32_t v = (s1 + s2) >> 1;
        return (v ^ (((t >> (10u + (b >> 6))) & 1u) ? (c >> 3) : 0u)) & 255u;
    }
    case 1: {   // Hollow Organ. a: fifth, b: octave, c: tremor speed
        uint32_t v = 32u + ((t * 2u) & 128u ? 96u : 0u) + ((t * 3u) & 128u ? (a * 80u) >> 8 : 0u)
                   + ((t * 4u) & 128u ? (b * 47u) >> 8 : 0u);
        if ((t >> (7u + (c >> 5))) & 1u) v = 32u + ((v * 3u) >> 2);
        return v & 255u;
    }
    case 2: {   // Pulse Sweep. a: sweep speed, b: sweep depth, c: low octave
        const uint32_t m = tri8(t >> (2u + (a >> 5)));
        const uint32_t width = 24u + ((m * (64u + (b >> 1))) >> 8);
        uint32_t v = ((t * 2u) & 255u) < width ? 208u : 48u;
        if (t & 128u) v += c >> 3;
        return v & 255u;
    }
    case 3: {   // Fold Bell. a: fold amount, b: fold sweep speed, c: stepped shift
        const uint32_t x = tri8(t * 4u);
        const uint32_t g = 64u + a + (tri8(t >> (5u + (b >> 6))) >> 1);
        return tri8(((x * g) >> 6) + ((c * ((t >> 11) & 3u)) >> 2));
    }
    case 4: {   // Two Clocks. a: first length, b: second length, c: slow steps
        const uint32_t p = 48u + (a >> 2), q = 64u + (b >> 2);
        const uint32_t v = (((t % p) << 8) / p + ((t % q) << 8) / q) >> 1;
        return (v ^ ((t >> 10) & (c >> 3))) & 255u;
    }
    case 5: {   // Ladder. a: step length, b: order of the intervals, c: under voice
        const uint32_t step = (t >> (9u + (a >> 6))) & 7u;
        const uint32_t k = 2u + ((step * (1u + (b >> 5)) + (step >> 1)) & 7u);
        return ((((t * k) & 255u) >> 1) + ((t & c) >> 1)) & 255u;
    }
    case 6: {   // Old Tune. a: note length, b: which tune, c: where the tune starts
        static const uint32_t scale[8] = {8, 9, 10, 12, 13, 15, 16, 20};
        const uint32_t i = ((t >> (10u + (a >> 6))) + (c >> 4)) & 15u;
        const uint32_t n = scale[(i * ((b >> 2) | 1u) * 3u + i * i + (b >> 5)) & 7u];
        const uint32_t v = ((t * n) >> 2) & 255u;
        return (((v * 3u) >> 2) + ((t & 256u) ? 48u : 0u)) & 255u;
    }
    case 7: {   // Plucks. a: pluck speed, b: pluck pitch, c: second accent
        const uint32_t s = (t >> (3u + (a >> 6))) & 255u;
        const int32_t env = (int32_t)(255u - s);
        int32_t x = (int32_t)((t * (2u + (b >> 6)) + ((t * (b & 63u)) >> 6)) & 255u) - 128;
        if ((t >> (11u + (a >> 6))) & 1u) x = (int32_t)((uint32_t)(x + 128) ^ (c >> 1)) - 128;
        return (uint32_t)(128 + ((x * env) >> 8)) & 255u;
    }
    case 8: {   // Thump. a: tempo, b: drum pitch, c: tick noise
        const uint32_t len = 2048u << (a >> 6), p = t & (len - 1u);
        const uint32_t m = 6u + (b >> 4);
        const uint32_t ph = (uint32_t)(((uint64_t)p * (2u * len - p) * m) / (2u * len));
        const int32_t env = (int32_t)(((len - p) * 255u) / len);
        int32_t v = 128 + ((((int32_t)tri8(ph * 2u) - 128) * env) >> 8);
        if ((p & ((len >> 2) - 1u)) < (len >> 5)) v += ((int32_t)((hash32(t) >> 24) & c) - (int32_t)(c >> 1)) >> 1;
        return (uint32_t)v & 255u;
    }
    case 9: {   // Cross Beat. a: first cycle, b: second cycle, c: grain
        uint32_t v = 64u + ((t * 2u) & 127u);
        if (((t >> 9) % (3u + (a >> 6))) == 0u) v = (t * 8u) & 255u;
        if (((t >> 8) % (4u + (b >> 5))) == 0u) v ^= ((t * 13u) >> 2) & (c | 64u);
        return v & 255u;
    }
    case 10: {  // Box Kit. a: kick pattern, b: snare pattern, c: hats and tails
        const uint32_t step = (t >> 10) & 7u, p = t & 1023u;
        const uint32_t env = 255u - (p >> 2);
        int32_t v = 96 + (int32_t)((t & 255u) >> 2);
        if (((a | 1u) >> step) & 1u)
            v = 128 + ((((int32_t)tri8((p * (2048u - p)) >> 10) - 128) * (int32_t)env) >> 8);
        if (((b | 16u) >> step) & 1u)
            v += (((int32_t)(hash32(t) >> 24) - 128) * (int32_t)env) >> 9;
        if ((step & 1u) && p < 64u + c) v += (t & 2u) ? (int32_t)(c >> 3) : -(int32_t)(c >> 3);
        return v < 0 ? 0u : v > 255 ? 255u : (uint32_t)v;
    }
    case 11: {  // Lattice. a: xor shift, b: second voice, c: pattern shift
        const uint32_t x = (t * 2u) ^ (t >> (1u + (a >> 6)));
        const uint32_t y = (t * (1u + (b >> 6))) & (t >> (6u + (c >> 6)));
        return (x + y + ((t * (b & 63u)) >> 7)) & 255u;
    }
    case 12: {  // Weave. a: first thread, b: second thread, c: how far they climb
        const uint32_t x = (t >> (8u + (a >> 6))) | (t >> (11u + (b >> 6)));
        const uint32_t k = 1u + (x & (3u + (c >> 5)));
        return (t * k + ((t * (a & 63u)) >> 8) + ((t >> 5) & (b & 63u))) & 255u;
    }
    case 13: {  // Square Law. a: brightness, b: second pitch, c: bit mask
        const uint32_t x = (t * t) >> (4u + (a >> 6));
        return ((x & (c | 63u)) ^ (t * (1u + (b >> 6))) ^ ((t * (a & 63u)) >> 8)) & 255u;
    }
    case 14: {  // Runaway. a: how fast it climbs, b: seed of the climb, c: bit window
        const uint32_t x = t * ((t >> (5u + (a >> 6))) | (b | 1u));
        return ((x >> (c >> 6)) ^ (t >> 3) ^ ((t * (c & 63u)) >> 7)) & 255u;
    }
    default: {  // Static. a: noise clock, b: noise against tone, c: tone pitch
        const uint32_t n = hash32(t >> (a >> 6)) >> 24;
        const uint32_t tone = (t * (2u + (c >> 4))) & 255u;
        const uint32_t w = 128u + (b >> 1);
        return ((n * w + tone * (256u - w)) >> 8) & 255u;
    }
    }
}

} // namespace gz
