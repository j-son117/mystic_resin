#include "core/Energy.h"
#include <algorithm>

bool EnergyMeter::trySpend(float cost) {
    if (cost <= 0.0f) return true;          // free actions always work
    if (m_cur < cost) return false;
    m_cur -= cost;
    m_pause = m_delay;
    return true;
}

void EnergyMeter::update(float dt) {
    if (dt <= 0.0f) return;
    if (m_pause > 0.0f) {
        m_pause -= dt;
        if (m_pause > 0.0f) return;
        dt = -m_pause;                       // the time left over after the pause ended
        m_pause = 0.0f;
    }
    m_cur = std::min(m_max, m_cur + m_regen * dt);
}
