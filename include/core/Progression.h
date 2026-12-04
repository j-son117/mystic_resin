#pragma once

// ---------------------------------------------------------------------------------------------
// CORE (reusable): levels and XP. Pure maths, no game words, no SDL.
// ---------------------------------------------------------------------------------------------

// Tuning numbers (later loaded from data/tuning.json).
struct XpTuning {
    int   levelCap = 100;
    float base     = 100.0f;   // XP to go from level L to L+1  =  base x L ^ exponent
    float exponent = 1.5f;
    float killsPerLevel = 12.0f;   // killing this many mobs of your own level earns one level (a weight-1.0 mob)
};

// XP needed to go from `level` to the next one. 0 at or above the level cap.
//   level 1: 100,  level 10: 3162,  level 50: 35355,  level 99: 98504
long long xpToNext(int level, const XpTuning& t);

// XP for killing a mob of `mobLevel`. It follows the same curve as levelling, so a tougher mob always pays more:
//   killXp = (XP to climb out of that level) / killsPerLevel x weight
// A weight of 1.0 is a normal mob, 0 pays nothing (allies). Works at the level cap too.
long long killXp(int mobLevel, float weight, const XpTuning& t);

// A character's place on the curve.
struct Progress {
    int       level = 1;
    long long xp    = 0;      // XP earned INSIDE the current level (resets on level-up)
};

// Adds XP, levelling up as many times as it pays for, and carries leftover XP forward.
// Returns how many levels were gained. At the cap, XP stops piling up (xp stays 0).
// Negative or zero amounts do nothing.
int addXp(Progress& p, long long amount, const XpTuning& t);

// Total XP to climb from level 1 to `level` (the cost of the whole climb so far).
long long totalXpToReach(int level, const XpTuning& t);
