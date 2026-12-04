#include "core/Damage.h"
#include <algorithm>
#include <cmath>

void Resistances::add(int type, float amount) {
    if (type < 0) return;                                    // ignore nonsense indexes
    if (static_cast<size_t>(type) >= m_values.size()) m_values.resize(type + 1, 0.0f);
    m_values[type] += amount;
}

float Resistances::total(int type) const {
    if (type < 0 || static_cast<size_t>(type) >= m_values.size()) return 0.0f;
    return m_values[type];
}

int computeDamage(const DamageHit& hit, const Resistances& target, const DamageTuning& t) {
    if (hit.raw <= 0.0f) return 0;
    float net = hit.mod - target.total(hit.type);
    if (net <= 0.0f) return 0;                       // resistance meets or beats the attacker's modifier
    float dmg = hit.raw * net;
    if (hit.crit) dmg *= t.critMult;
    return std::max(1, static_cast<int>(std::lround(dmg)));
}
