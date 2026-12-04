#pragma once
#include <cstdint>

// ---------------------------------------------------------------------------------------------
// CORE (reusable): a tiny random number generator. We write our own instead of using the standard
// library's so the same seed gives the SAME numbers on every computer, which makes tests and
// saved games reproducible. (xorshift32)
// ---------------------------------------------------------------------------------------------
class Rng {
public:
    // The seed is scrambled and a few numbers are thrown away, because xorshift gives very similar first
    // numbers for small, similar seeds (5000, 5001, 5002...).
    explicit Rng(uint32_t seed = 12345u) : m_s(scramble(seed)) { for (int i = 0; i < 8; ++i) next(); }

    uint32_t next() { m_s ^= m_s << 13; m_s ^= m_s >> 17; m_s ^= m_s << 5; return m_s; }
    float unit()    { return static_cast<float>(next() >> 8) / 16777216.0f; }          // 0 up to (not incl.) 1
    int   range(int lo, int hi) {                                                       // lo..hi, both included
        if (hi <= lo) return lo;
        return lo + static_cast<int>(next() % static_cast<uint32_t>(hi - lo + 1));
    }
private:
    static uint32_t scramble(uint32_t seed) { uint32_t s = seed * 2654435761u; return s == 0 ? 1u : s; }   // 0 would get stuck
    uint32_t m_s;
};
