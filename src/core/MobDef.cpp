#include "core/MobDef.h"
#include <algorithm>

MobStats statsAt(const MobDef& d, int level, const XpTuning& xp) {
    level = std::max(1, level);
    MobStats s;
    s.level       = level;
    s.maxHp       = std::max(1, d.baseHp + d.hpPerLevel * level);
    s.damage      = std::max(0.0f, d.baseDamage + d.damagePerLevel * static_cast<float>(level));
    s.modifier    = std::max(0.0f, d.modBase + d.modPerLevel * static_cast<float>(level - 1));
    s.maxEnergy   = d.ranged ? std::max(0.0f, d.baseEnergy + d.energyPerLevel * static_cast<float>(level)) : 0.0f;
    s.energyRegen = d.ranged ? d.energyRegen : 0.0f;
    s.shotCost    = d.ranged ? d.shotCost : 0.0f;
    s.moveSpeed   = std::max(0.0f, d.moveSpeed);
    s.xp          = killXp(level, d.xpWeight, xp);
    return s;
}

bool MobDb::add(MobDef def) {
    if (def.id.empty() || find(def.id) != nullptr) return false;
    m_mobs.push_back(std::move(def));
    return true;
}

const MobDef* MobDb::find(const std::string& id) const {
    for (const auto& m : m_mobs) if (m.id == id) return &m;
    return nullptr;
}
