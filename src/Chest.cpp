#include "Chest.h"

int ChestSystem::nearestOpenable(Vec2 from, float reach) const {
    int   best = -1;
    float bestDist = reach;                      // anything farther than `reach` is ignored
    for (int i = 0; i < static_cast<int>(m_chests.size()); ++i) {
        if (m_chests[i].opened) continue;
        const float d = length(m_chests[i].pos - from);
        if (d <= bestDist) { bestDist = d; best = i; }
    }
    return best;
}

const Chest* ChestSystem::open(int index) {
    if (index < 0 || index >= static_cast<int>(m_chests.size())) return nullptr;
    Chest& c = m_chests[index];
    if (c.opened) return nullptr;
    c.opened = true;
    return &c;
}
