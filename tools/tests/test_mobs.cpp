#include <cstdio>
#include <cmath>
#include "core/Mob.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)
static bool near(float a, float b) { return std::fabs(a - b) < 0.001f; }

int main() {
    DamageTypeTable types;
    for (const char* n : {"blunt", "stab", "ranged", "fire", "water"}) types.add(n);
    DamageTuning t;

    MobDef knight; knight.id = "knight"; knight.damageType = "stab";
    knight.baseHp = 60; knight.hpPerLevel = 12; knight.baseDamage = 6; knight.damagePerLevel = 1.2f;
    knight.baseResist.push_back({"stab", 0.3f});

    MobDef wiz; wiz.id = "dark_wizard"; wiz.damageType = "fire"; wiz.ranged = true;
    wiz.xpWeight = 1.5f;
    wiz.baseEnergy = 40; wiz.energyPerLevel = 2; wiz.energyRegen = 8; wiz.shotCost = 20;

    { // health, damage and energy all scale with level
        MobStats a = statsAt(wiz, 1), b = statsAt(wiz, 50);
        CHECK(b.maxHp > a.maxHp && b.damage > a.damage && b.maxEnergy > a.maxEnergy);
        CHECK(statsAt(knight, 10).maxHp == 180 && near(statsAt(knight, 10).damage, 18.0f));
        CHECK(statsAt(knight, 0).level == 1);
        MobDef eagle; eagle.moveSpeed = 1.7f; CHECK(near(statsAt(eagle, 5).moveSpeed, 1.7f) && near(statsAt(knight, 5).moveSpeed, 1.0f));
        CHECK(statsAt(knight, 50).xp > statsAt(knight, 10).xp * 10 && statsAt(wiz, 10).xp > statsAt(knight, 10).xp);   // XP scales with level and weight                        // nonsense level counts as 1
    }
    { // the modifier starts at 100% and gains 1% per level above 1
        CHECK(near(statsAt(knight, 1).modifier, 1.0f));
        CHECK(near(statsAt(knight, 21).modifier, 1.2f));
        CHECK(near(statsAt(knight, 100).modifier, 1.99f));
    }
    { // melee mobs have no energy meter and attack freely
        Mob m(knight, 5, types); DamageHit h;
        CHECK(!m.isRanged() && statsAt(knight, 5).maxEnergy == 0.0f);
        for (int i = 0; i < 100; ++i) CHECK(m.tryAttack(h));
        CHECK(h.type == 1 && near(h.raw, 12.0f));                    // stab = index 1
    }
    { // a spawned mob has full health, its level, and its template resistances
        Mob m(knight, 10, types);
        CHECK(m.level() == 10 && m.maxHp() == 180 && m.hp() == 180);
        CHECK(near(m.resistances().total(1), 0.3f));
    }
    { // ranged mobs run dry: level 1 energy = 42, cost 20 -> exactly two shots, then empty
        Mob m(wiz, 1, types); DamageHit h;
        CHECK(m.tryAttack(h) && m.tryAttack(h) && !m.tryAttack(h));
        CHECK(h.type == 3);                                          // fire = index 3
    }
    { // energy comes back, but only after the half-second pause
        Mob m(wiz, 1, types); DamageHit h;
        m.tryAttack(h); m.tryAttack(h);                              // 2 left of 42
        for (int i = 0; i < 24; ++i) m.update(1.0f / 60.0f);         // 0.4s: still paused
        CHECK(!m.tryAttack(h));
        for (int i = 0; i < 90; ++i) m.update(1.0f / 60.0f);         // 1.5s more: regen 8/s ~ 11 energy
        CHECK(m.energy().current() > 12.0f && m.energy().current() < 20.0f);   // about 14: not enough for a shot yet
        CHECK(!m.tryAttack(h));
        for (int i = 0; i < 300; ++i) m.update(1.0f / 60.0f);        // plenty of time
        CHECK(near(m.energy().current(), m.energy().max()));         // never above max
    }
    { // higher level = bigger energy cap = more shots in a row
        Mob lo(wiz, 1, types), hi(wiz, 50, types); DamageHit h; int a = 0, b = 0;
        while (lo.tryAttack(h)) ++a;
        while (hi.tryAttack(h)) ++b;
        CHECK(b > a);
    }
    { // the point of the modifier: a high-level mob hurts a player with 100% fire resistance
        Actor player(50, 1000); player.resistances().add(3, 1.0f);
        Mob low(wiz, 5, types), high(wiz, 60, types); DamageHit h;
        low.tryAttack(h);  int dLow = player.takeDamage(h, t);        // modifier 1.04 vs 100%: only 4% gets through
        high.tryAttack(h); int dHigh = player.takeDamage(h, t);       // modifier 1.59 vs 100%: 59% gets through
        CHECK(dLow >= 1 && dLow <= 2);
        CHECK(dHigh > dLow * 10);
    }
    { // unknown damage type in the template falls back safely
        MobDef odd; odd.id = "odd"; odd.damageType = "plasma";
        Mob m(odd, 3, types); DamageHit h; CHECK(m.tryAttack(h) && h.type == 0);
    }
    { // template database
        MobDb db; MobDef nameless;
        CHECK(db.add(knight) && db.add(wiz) && !db.add(knight) && !db.add(nameless));
        CHECK(db.find("dark_wizard") != nullptr && db.find("orc") == nullptr);
    }

    if (fails == 0) std::printf("mob tests passed\n");
    return fails;
}
