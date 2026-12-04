#include "core/Progression.h"
#include <algorithm>
#include <cmath>

long long xpToNext(int level, const XpTuning& t) {
    if (level < 1) level = 1;
    if (level >= t.levelCap) return 0;
    return std::llround(t.base * std::pow(static_cast<double>(level), static_cast<double>(t.exponent)));
}

long long killXp(int mobLevel, float weight, const XpTuning& t) {
    if (weight <= 0.0f) return 0;
    int lv = std::min(std::max(mobLevel, 1), std::max(1, t.levelCap - 1));      // the curve itself stops at the cap
    double climb = static_cast<double>(t.base) * std::pow(static_cast<double>(lv), static_cast<double>(t.exponent));
    return std::max<long long>(1, std::llround(climb / std::max(1.0f, t.killsPerLevel) * static_cast<double>(weight)));
}

int addXp(Progress& p, long long amount, const XpTuning& t) {
    if (amount <= 0) return 0;
    if (p.level < 1) p.level = 1;
    if (p.level >= t.levelCap) { p.xp = 0; return 0; }

    int gained = 0;
    p.xp += amount;
    while (p.level < t.levelCap) {
        long long need = xpToNext(p.level, t);
        if (p.xp < need) break;
        p.xp -= need;
        ++p.level;
        ++gained;
    }
    if (p.level >= t.levelCap) p.xp = 0;
    return gained;
}

long long totalXpToReach(int level, const XpTuning& t) {
    long long sum = 0;
    for (int l = 1; l < level && l < t.levelCap; ++l) sum += xpToNext(l, t);
    return sum;
}
