#pragma once
#include <cmath>

// A 2D point or direction, in PIXELS (world coordinates).
// This header has no SDL in it on purpose: game logic that only needs maths
// can then be tested without opening a window.
struct Vec2 {
    float x = 0.0f;
    float y = 0.0f;
};

inline Vec2  operator+(Vec2 a, Vec2 b)  { return {a.x + b.x, a.y + b.y}; }
inline Vec2  operator-(Vec2 a, Vec2 b)  { return {a.x - b.x, a.y - b.y}; }
inline Vec2  operator*(Vec2 a, float s) { return {a.x * s, a.y * s}; }

inline float length(Vec2 v) { return std::sqrt(v.x * v.x + v.y * v.y); }

// Same direction, length 1. A zero vector stays zero (so "no input" stays "no movement").
inline Vec2 normalized(Vec2 v) {
    float len = length(v);
    if (len < 1e-6f) return {0.0f, 0.0f};
    return {v.x / len, v.y / len};
}
