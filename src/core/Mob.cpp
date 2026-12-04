#include "core/Mob.h"
#include <algorithm>

Mob::Mob(const MobDef& def, int level, const DamageTypeTable& types)
    : Actor(level, 1), m_defId(def.id), m_stats(statsAt(def, level)), m_ranged(def.ranged) {
    setLevel(m_stats.level);
    setMaxHp(m_stats.maxHp);
    heal(maxHp());
    m_energy = EnergyMeter(m_stats.maxEnergy, m_stats.energyRegen);
    m_damageType = std::max(0, types.indexOf(def.damageType));    // unknown name falls back to type 0
    for (const auto& r : def.baseResist) {
        int type = types.indexOf(r.first);
        if (type >= 0) resistances().add(type, r.second);
    }
}

bool Mob::tryAttack(DamageHit& out) {
    if (m_ranged && !m_energy.trySpend(m_stats.shotCost)) return false;
    out.raw  = m_stats.damage;
    out.type = m_damageType;
    out.mod  = m_stats.modifier;
    out.crit = false;
    return true;
}
