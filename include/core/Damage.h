#pragma once
#include <vector>

// ---------------------------------------------------------------------------------------------
// CORE (reusable): damage and resistances. Knows nothing about fire, knights or this game.
// A "damage type" is just a number: 0, 1, 2... The NAMES of the types live in a data file.
// ---------------------------------------------------------------------------------------------

// Numbers you tune in one place (later loaded from data/tuning.json).
// There is NO resistance cap: resistance can reach 100% or more. What stops it from being "immune
// to everything" is the attacker's damage modifier, which is subtracted against it (see computeDamage).
struct DamageTuning {
    float critMult = 2.0f;   // damage multiplier on a critical hit
};

// One attack arriving at a target.
struct DamageHit {
    float raw  = 0.0f;   // the attack's base damage
    int   type = 0;      // which damage type (index into the game's list of types)
    float mod  = 1.0f;   // the ATTACKER'S damage modifier for this type. 1.0 = 100%, 1.2 = 120%.
                         // Weapons and staffs get this from workbench upgrades; mobs get it from data.
    bool  crit = false;
};

// A list of resistances, one per damage type. 0.25 = 25% less damage. Negative = weakness.
class Resistances {
public:
    // Adds to the running total for `type` (gear pieces stack by calling this once per piece).
    void  add(int type, float amount);
    // The running total for `type`. 1.0 = 100%. Types never set read as 0. No cap.
    float total(int type) const;

private:
    std::vector<float> m_values;   // index = damage type
};

// Net strength = attacker's modifier - target's resistance (both as fractions, 1.0 = 100%).
// Example: a dark wizard with 120% fire damage hits a player with 100% fire resistance: 1.2 - 1.0 = 0.2,
// so 20% of the raw damage gets through. If the net is 0 or less the hit does nothing (immune).
// Damage = raw x net, x critMult on a crit. A hit with positive net strength always does at least 1.
int computeDamage(const DamageHit& hit, const Resistances& target, const DamageTuning& t);
