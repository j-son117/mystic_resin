#pragma once
#include <string>
#include <vector>
#include "core/Actor.h"

// ---------------------------------------------------------------------------------------------
// CORE (reusable): what a "class" IS, as plain data. There is no Knight or Mage in C++.
// A class is one record read from data/classes.json. Another game just writes different records.
// ---------------------------------------------------------------------------------------------

// The game's list of damage types, in order. Position in the list = the number the damage code uses.
class DamageTypeTable {
public:
    void add(const std::string& name)        { m_names.push_back(name); }
    int  count() const                       { return static_cast<int>(m_names.size()); }
    const std::string& name(int i) const     { return m_names.at(static_cast<size_t>(i)); }
    // Position of `name`, or -1 if there is no such type.
    int  indexOf(const std::string& name) const;
private:
    std::vector<std::string> m_names;
};

struct ClassDef {
    std::string id;               // "knight" (what saves and data files refer to)
    std::string displayName;      // "Knight" (what the player sees)

    int   baseHp      = 100;      // max HP = baseHp + hpPerLevel * level
    int   hpPerLevel  = 10;
    float maxEnergy   = 100.0f;   // size of the shared energy meter
    float energyRegen = 10.0f;    // meter refill per second
    float moveSpeed   = 1.0f;     // multiplier on the base walk speed (1.0 = normal)
    float critChance  = 0.05f;    // 0.05 = 5%

    // Resistance this class has before any gear, one value per damage type (usually all 0).
    std::vector<std::pair<std::string, float>> baseResist;

    std::string armorWeight;                 // "heavy", "medium", "robe": gear data uses this
    std::vector<std::string> weaponKinds;    // weapon kinds this class may equip
    std::vector<std::string> abilities;      // ability ids; the GAME layer supplies the behaviour

    int maxHpAt(int level) const;

    // Sets an Actor up as this class at `level`: level, max HP (full health), base resistances.
    void applyTo(Actor& actor, int level, const DamageTypeTable& types) const;
};

// All the classes the game knows about.
class ClassDb {
public:
    // Adds a class. Returns false (and ignores it) if the id is empty or already used.
    bool add(ClassDef def);
    // nullptr if there is no such class. The pointer stays valid until the next add().
    const ClassDef* find(const std::string& id) const;
    const std::vector<ClassDef>& all() const { return m_classes; }
    void clear() { m_classes.clear(); }
private:
    std::vector<ClassDef> m_classes;
};
