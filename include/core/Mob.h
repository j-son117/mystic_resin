#pragma once
#include <string>
#include "core/Actor.h"
#include "core/ClassDef.h"   // DamageTypeTable
#include "core/Energy.h"
#include "core/MobDef.h"

// ---------------------------------------------------------------------------------------------
// CORE (reusable): one live mob. It IS an Actor (HP, resistances, takeDamage) plus an energy
// meter and the stats it was spawned with. It keeps a COPY of its stats, so it never depends on
// the template still being around.
// ---------------------------------------------------------------------------------------------
class Mob : public Actor {
public:
    Mob(const MobDef& def, int level, const DamageTypeTable& types);

    const std::string& defId() const { return m_defId; }
    const MobStats&    stats() const { return m_stats; }
    const EnergyMeter& energy() const { return m_energy; }
    bool  isRanged() const { return m_ranged; }

    // Per-tick upkeep (energy refill).
    void update(float dt) { m_energy.update(dt); }

    // Tries to attack. Melee mobs always can. Ranged mobs need enough energy, which this spends.
    // On success fills `out` with the hit (raw damage, damage type, this mob's modifier) and returns true.
    bool tryAttack(DamageHit& out);

private:
    std::string m_defId;
    MobStats    m_stats;
    EnergyMeter m_energy;
    int         m_damageType = 0;
    bool        m_ranged = false;
};
