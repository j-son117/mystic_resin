#include <cstdio>
#include "core/Relations.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)

int main() {
    Relations r;
    for (const char* n : {"player", "ally", "F1", "F2"}) r.addFaction(n);
    r.addFaction("wildlife", true); r.addFaction("miniboss", true);
    r.setHostile("F1", "F2"); r.setHostile("F1", "player"); r.setHostile("player", "F2"); r.setHostile("F1", "ally"); r.setHostile("F2", "ally");

    { // listed pairs are hostile both ways; unlisted pairs are not
        CHECK(r.hostile("F1", "F2") && r.hostile("F2", "F1"));
        CHECK(r.hostile("F1", "player") && r.hostile("player", "F2"));
        CHECK(!r.hostile("player", "ally") && !r.hostile("ally", "player"));
    }
    { // wildlife and the miniboss are hostile to everyone, and everyone to them, but not to their own kind
        for (const char* n : {"player", "ally", "F1", "F2", "miniboss"}) CHECK(r.hostile("wildlife", n) && r.hostile(n, "wildlife"));
        CHECK(r.hostile("miniboss", "F1") && r.hostile("player", "miniboss"));
        CHECK(!r.hostile("wildlife", "wildlife") && !r.hostile("F1", "F1") && !r.hostile("miniboss", "miniboss"));
    }
    { // empty and unknown factions are hostile to nobody (a mob with no faction does not start fights)
        CHECK(!r.hostile("", "F1") && !r.hostile("F1", "") && !r.hostile("ghost", "wildlife") && !r.hostile("wildlife", "ghost"));
        CHECK(r.known("F1") && !r.known("ghost"));
    }
    { // clearing forgets everything
        r.clear(); CHECK(!r.hostile("F1", "F2") && !r.known("wildlife"));
    }
    if (fails == 0) std::printf("relations tests passed\n");
    return fails;
}
