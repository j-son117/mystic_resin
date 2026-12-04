#include <cstdlib>
#include <cstdio>
#include "core/Progression.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)

int main() {
    XpTuning t;

    { // matches the design doc: level 10 about 3,200, level 50 about 35,000
        CHECK(xpToNext(1, t) == 100);
        CHECK(xpToNext(10, t) == 3162);
        CHECK(xpToNext(50, t) == 35355);
        CHECK(xpToNext(100, t) == 0 && xpToNext(150, t) == 0);   // nothing past the cap
        CHECK(xpToNext(0, t) == 100);                              // nonsense level counts as 1
    }
    { // the whole climb is roughly 4 million XP
        long long total = totalXpToReach(100, t);
        CHECK(total > 3900000 && total < 4100000);
        CHECK(totalXpToReach(1, t) == 0);
    }
    { // kill XP follows the level curve: a tougher mob pays more, weights scale it, allies pay nothing, the cap does not zero it
        CHECK(killXp(1, 1.0f, t) == 8 && killXp(10, 1.0f, t) == 264);          // 100 x L^1.5 / 12
        CHECK(killXp(50, 1.0f, t) > killXp(10, 1.0f, t) * 10);
        CHECK(killXp(20, 1.5f, t) == killXp(20, 1.0f, t) * 3 / 2 || killXp(20, 1.5f, t) == killXp(20, 1.0f, t) * 3 / 2 + 1);
        CHECK(killXp(30, 0.0f, t) == 0 && killXp(100, 1.0f, t) > 0 && killXp(0, 1.0f, t) == killXp(1, 1.0f, t));
        // killing killsPerLevel mobs of your own level pays about one level
        CHECK(std::llabs(killXp(25, 1.0f, t) * 12 - xpToNext(25, t)) <= 6);
    }
    { // small gains stay inside the level
        Progress p; CHECK(addXp(p, 40, t) == 0 && p.level == 1 && p.xp == 40);
    }
    { // exactly enough levels up and carries nothing
        Progress p; CHECK(addXp(p, 100, t) == 1 && p.level == 2 && p.xp == 0);
    }
    { // leftover carries over
        Progress p; addXp(p, 130, t);
        CHECK(p.level == 2 && p.xp == 30);
    }
    { // one big reward can pay for several levels (100 + 283 + 520 = 903)
        Progress p; CHECK(addXp(p, 903 + 7, t) == 3 && p.level == 4 && p.xp == 7);
    }
    { // zero or negative XP does nothing
        Progress p; CHECK(addXp(p, 0, t) == 0 && addXp(p, -50, t) == 0 && p.level == 1 && p.xp == 0);
    }
    { // the cap: you stop at 100 and XP stops piling up
        Progress p; p.level = 99;
        CHECK(addXp(p, xpToNext(99, t) + 5000, t) == 1 && p.level == 100 && p.xp == 0);
        CHECK(addXp(p, 1000000, t) == 0 && p.level == 100 && p.xp == 0);
    }
    { // a different game can use a different cap and curve
        XpTuning small; small.levelCap = 10; small.base = 50; small.exponent = 1.0f;
        Progress p; addXp(p, 1000000, small);
        CHECK(p.level == 10);
        CHECK(xpToNext(3, small) == 150);
    }

    if (fails == 0) std::printf("progression tests passed\n");
    return fails;
}
