#pragma once
#include <string>
#include <vector>
#include <utility>
#include "core/Perception.h"
#include "core/Progression.h"

// ---------------------------------------------------------------------------------------------
// CORE (reusable): a mob TEMPLATE, as plain data from data/mobs.json. "dark_wizard" is a record,
// not a C++ class. The same template makes a level-12 mob or a level-100 one.
// ---------------------------------------------------------------------------------------------
struct MobDef {
    std::string id;
    std::string displayName;
    std::string damageType;          // name from the damage type list, e.g. "fire"

    // Growth. Each stat = base + perLevel x level, except the damage modifier (see MobStats).
    int   baseHp          = 30;
    int   hpPerLevel      = 8;
    float baseDamage      = 5.0f;    // raw damage of one attack
    float damagePerLevel  = 1.0f;
    float modBase         = 1.0f;    // damage modifier at level 1 (1.0 = 100%)
    float modPerLevel     = 0.01f;   // modifier gained per level above 1: +1% each
    std::string faction;               // empty = taken from the camp or spawn point that makes it (wildlife says "wildlife")
    float moveSpeed       = 1.0f;    // multiplier on the base walk speed (an eagle is fast, a bear is slow)
    float xpWeight        = 1.0f;    // how much XP a kill pays versus a normal mob of the same level (0 = none)

    // Ranged and caster mobs have an energy meter, so they can only attack so often.
    bool  ranged          = false;
    float baseEnergy      = 0.0f;
    float energyPerLevel  = 0.0f;
    float energyRegen     = 0.0f;    // refilled per second
    float shotCost        = 0.0f;    // energy per attack (0 for melee mobs)

    SenseParams senses;                                      // sight, hearing and alert ranges

    std::vector<std::pair<std::string, float>> baseResist;   // by damage type name; negative = weak
};

// What a mob of this template really has at a given level.
struct MobStats {
    int   level       = 1;
    int   maxHp       = 1;
    float damage      = 0.0f;
    float modifier    = 1.0f;
    float maxEnergy   = 0.0f;
    float energyRegen = 0.0f;
    float shotCost    = 0.0f;
    float moveSpeed   = 1.0f;
    long long xp      = 0;       // XP a kill pays: scales with the mob's level (see killXp)
};

MobStats statsAt(const MobDef& def, int level, const XpTuning& xp = XpTuning{});

class MobDb {
public:
    bool add(MobDef def);                          // false for an empty or duplicate id
    const MobDef* find(const std::string& id) const;
    const std::vector<MobDef>& all() const { return m_mobs; }
    void clear() { m_mobs.clear(); }
private:
    std::vector<MobDef> m_mobs;
};
