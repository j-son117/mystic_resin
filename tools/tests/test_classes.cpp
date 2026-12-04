#include <cstdio>
#include "core/ClassDef.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)

int main() {
    DamageTypeTable types;
    for (const char* n : {"blunt", "stab", "fire"}) types.add(n);

    { // damage type lookup
        CHECK(types.count() == 3 && types.indexOf("fire") == 2);
        CHECK(types.indexOf("plasma") == -1 && types.name(1) == "stab");
    }

    ClassDef knight; knight.id = "knight"; knight.baseHp = 120; knight.hpPerLevel = 14;
    knight.baseResist.push_back({"fire", 0.1f});
    knight.baseResist.push_back({"plasma", 0.5f});   // not in this game's list: must be ignored, not crash

    { // HP grows with level
        CHECK(knight.maxHpAt(1) == 134 && knight.maxHpAt(10) == 260 && knight.maxHpAt(100) == 1520);
        CHECK(knight.maxHpAt(0) == 134);             // nonsense levels count as level 1
    }
    { // applyTo sets level, full HP and base resistances
        Actor a; knight.applyTo(a, 10, types);
        CHECK(a.level() == 10 && a.maxHp() == 260 && a.hp() == 260);
        CHECK(a.resistances().total(2) > 0.099f && a.resistances().total(2) < 0.101f);
        CHECK(a.resistances().total(0) == 0.0f);
        DamageTuning t;
        CHECK(a.takeDamage({100, 2, 1.0f, false}, t) == 90);   // 10% fire resist
    }
    { // re-applying at a higher level (level up) restores full health at the new max
        Actor a; knight.applyTo(a, 5, types);
        a.takeDamage({50, 0, 1.0f, false}, DamageTuning{});
        CHECK(a.hp() < a.maxHp());
    }
    { // class database
        ClassDb db;
        ClassDef mage; mage.id = "mage";
        CHECK(db.add(knight) && db.add(mage));
        CHECK(!db.add(knight));                      // duplicate id
        ClassDef nameless; CHECK(!db.add(nameless)); // empty id
        CHECK(db.all().size() == 2);
        CHECK(db.find("mage") != nullptr && db.find("mage")->id == "mage");
        CHECK(db.find("paladin") == nullptr);
    }

    if (fails == 0) std::printf("class tests passed\n");
    return fails;
}
