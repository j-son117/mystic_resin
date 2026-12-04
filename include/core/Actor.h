#pragma once
#include "Vec2.h"
#include "core/Damage.h"

// ---------------------------------------------------------------------------------------------
// CORE (reusable): anything that can fight and be hurt. Players and mobs both build on this.
// No SDL, no game words. It only holds numbers and the rules for changing them.
// ---------------------------------------------------------------------------------------------
class Actor {
public:
    Actor() = default;
    Actor(int level, int maxHp) : m_level(level), m_maxHp(maxHp), m_hp(maxHp) {}

    // The "const" after the ) means: this function only LOOKS, it never changes the Actor.
    int   level()  const { return m_level; }
    int   hp()     const { return m_hp; }
    int   maxHp()  const { return m_maxHp; }
    bool  isDead() const { return m_hp <= 0; }
    Vec2  position() const { return m_pos; }

    void setPosition(Vec2 p)         { m_pos = p; }
    void setLevel(int level)         { m_level = level; }
    // Changing max HP keeps the same FRACTION of health (half health stays half health).
    void setMaxHp(int maxHp);

    Resistances&       resistances()       { return m_resist; }   // gear adds to this
    const Resistances& resistances() const { return m_resist; }   // combat reads from this

    // Applies one hit. Returns the damage actually taken (0 if already dead).
    // `const DamageTuning&` = "borrow the tuning numbers to read, do not copy them, do not change them".
    int takeDamage(const DamageHit& hit, const DamageTuning& tuning);

    // Restores health, never above max. A dead actor stays dead (revive is a separate decision).
    void heal(int amount);

private:
    int         m_level = 1;
    int         m_maxHp = 1;
    int         m_hp    = 1;
    Vec2        m_pos;
    Resistances m_resist;
};
