#include "core/ClassDef.h"
#include <algorithm>

int DamageTypeTable::indexOf(const std::string& name) const {
    for (size_t i = 0; i < m_names.size(); ++i)
        if (m_names[i] == name) return static_cast<int>(i);
    return -1;
}

int ClassDef::maxHpAt(int level) const {
    return std::max(1, baseHp + hpPerLevel * std::max(1, level));
}

void ClassDef::applyTo(Actor& actor, int level, const DamageTypeTable& types) const {
    actor.setLevel(level);
    actor.setMaxHp(maxHpAt(level));
    actor.heal(actor.maxHp());                       // start at full health
    for (const auto& r : baseResist) {
        int type = types.indexOf(r.first);
        if (type >= 0) actor.resistances().add(type, r.second);
    }
}

bool ClassDb::add(ClassDef def) {
    if (def.id.empty() || find(def.id) != nullptr) return false;
    m_classes.push_back(std::move(def));
    return true;
}

const ClassDef* ClassDb::find(const std::string& id) const {
    for (const auto& c : m_classes)
        if (c.id == id) return &c;
    return nullptr;
}
