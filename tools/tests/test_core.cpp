#include <cstdio>
#include "core/Actor.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)

int main() {
    DamageTuning t;                       // default: crit x2
    const int BLUNT = 0, FIRE = 3;

    { // no resistance, 100% modifier: full damage
        Resistances r;
        CHECK(computeDamage({100, BLUNT, 1.0f, false}, r, t) == 100);
    }
    { // 50% resist halves it
        Resistances r; r.add(BLUNT, 0.5f);
        CHECK(computeDamage({100, BLUNT, 1.0f, false}, r, t) == 50);
    }
    { // resistance only applies to its own type
        Resistances r; r.add(BLUNT, 0.5f);
        CHECK(computeDamage({100, FIRE, 1.0f, false}, r, t) == 100);
    }
    { // gear stacks with no cap: 3 x 40% = 120%
        Resistances r; r.add(FIRE, 0.4f); r.add(FIRE, 0.4f); r.add(FIRE, 0.4f);
        CHECK(r.total(FIRE) > 1.19f);
    }
    { // the user's example: 120% attacker vs 100% resist = 20% gets through
        Resistances r; r.add(FIRE, 1.0f);
        CHECK(computeDamage({100, FIRE, 1.2f, false}, r, t) == 20);
    }
    { // resistance above the attacker's modifier = immune (0 damage), never negative or healing
        Resistances r; r.add(FIRE, 1.5f);
        CHECK(computeDamage({100, FIRE, 1.2f, false}, r, t) == 0);
        CHECK(computeDamage({100, FIRE, 1.5f, false}, r, t) == 0);
    }
    { // a better weapon modifier beats the same resistance (workbench upgrades matter)
        Resistances r; r.add(BLUNT, 0.5f);
        CHECK(computeDamage({100, BLUNT, 1.0f, false}, r, t) == 50);
        CHECK(computeDamage({100, BLUNT, 1.3f, false}, r, t) == 80);
    }
    { // weakness: -50% resistance means 1.5x damage
        Resistances r; r.add(BLUNT, -0.5f);
        CHECK(computeDamage({100, BLUNT, 1.0f, false}, r, t) == 150);
    }
    { // crit doubles the result
        Resistances r; r.add(BLUNT, 0.5f);
        CHECK(computeDamage({100, BLUNT, 1.0f, true}, r, t) == 100);
    }
    { // tiny positive net still does at least 1; zero or negative raw does 0
        Resistances r; r.add(BLUNT, 0.99f);
        CHECK(computeDamage({1, BLUNT, 1.0f, false}, r, t) == 1);
        CHECK(computeDamage({0, BLUNT, 1.0f, false}, r, t) == 0);
        CHECK(computeDamage({-5, BLUNT, 1.0f, false}, r, t) == 0);
    }
    { // bad type index is harmless (treated as no resistance)
        Resistances r;
        CHECK(computeDamage({10, 99, 1.0f, false}, r, t) == 10);
        CHECK(computeDamage({10, -1, 1.0f, false}, r, t) == 10);
    }
    { // actor loses HP, never below 0, and dead actors take nothing
        Actor a(5, 50);
        CHECK(a.takeDamage({20, BLUNT, 1.0f, false}, t) == 20 && a.hp() == 30);
        CHECK(a.takeDamage({999, BLUNT, 1.0f, false}, t) == 30 && a.hp() == 0 && a.isDead());
        CHECK(a.takeDamage({10, BLUNT, 1.0f, false}, t) == 0 && a.hp() == 0);
    }
    { // actor uses its own resistances; an immune actor stays at full HP
        Actor a(1, 100); a.resistances().add(FIRE, 0.5f);
        CHECK(a.takeDamage({40, FIRE, 1.0f, false}, t) == 20 && a.hp() == 80);
        Actor g(1, 100); g.resistances().add(FIRE, 2.0f);
        CHECK(g.takeDamage({40, FIRE, 1.0f, false}, t) == 0 && g.hp() == 100);
    }
    { // heal clamps to max; cannot heal the dead
        Actor a(1, 100); a.takeDamage({60, BLUNT, 1.0f, false}, t);
        a.heal(1000); CHECK(a.hp() == 100);
        Actor d(1, 10); d.takeDamage({50, BLUNT, 1.0f, false}, t); d.heal(5); CHECK(d.isDead());
    }
    { // raising max HP keeps the same fraction of health
        Actor a(1, 100); a.takeDamage({50, BLUNT, 1.0f, false}, t);   // 50/100
        a.setMaxHp(200); CHECK(a.hp() == 100 && a.maxHp() == 200);
    }

    if (fails == 0) std::printf("core tests passed\n");
    return fails;
}
