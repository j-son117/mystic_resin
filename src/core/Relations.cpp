#include "core/Relations.h"

void Relations::addFaction(const std::string& name, bool hostileToAll) {
    if (name.empty()) return;
    m_known.insert(name);
    if (hostileToAll) m_hostileToAll.insert(name); else m_hostileToAll.erase(name);
}

void Relations::setHostile(const std::string& a, const std::string& b) {
    if (a.empty() || b.empty() || a == b) return;
    m_known.insert(a); m_known.insert(b);
    m_pairs.insert(a < b ? std::make_pair(a, b) : std::make_pair(b, a));
}

bool Relations::known(const std::string& name) const { return m_known.count(name) > 0; }

bool Relations::hostile(const std::string& a, const std::string& b) const {
    if (a.empty() || b.empty() || a == b) return false;
    if (!known(a) || !known(b)) return false;
    if (m_hostileToAll.count(a) || m_hostileToAll.count(b)) return true;
    return m_pairs.count(a < b ? std::make_pair(a, b) : std::make_pair(b, a)) > 0;
}

void Relations::clear() { m_known.clear(); m_hostileToAll.clear(); m_pairs.clear(); }
