#include "core/Actor.h"
#include <algorithm>

void Actor::setMaxHp(int maxHp) {
    maxHp = std::max(1, maxHp);
    float fraction = m_maxHp > 0 ? static_cast<float>(m_hp) / static_cast<float>(m_maxHp) : 1.0f;
    m_maxHp = maxHp;
    m_hp = isDead() ? 0 : std::max(1, static_cast<int>(fraction * static_cast<float>(maxHp) + 0.5f));
}

int Actor::takeDamage(const DamageHit& hit, const DamageTuning& tuning) {
    if (isDead()) return 0;
    int dmg = computeDamage(hit, m_resist, tuning);
    dmg = std::min(dmg, m_hp);          // overkill does not count, so HP never goes below 0
    m_hp -= dmg;
    return dmg;
}

void Actor::heal(int amount) {
    if (isDead() || amount <= 0) return;
    m_hp = std::min(m_maxHp, m_hp + amount);
}
