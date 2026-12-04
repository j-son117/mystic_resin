#include "core/Spawner.h"
#include <algorithm>
#include <cmath>

namespace {
const float kTwoPi = 6.28318530718f;

// A random point within `radius` of `center` (even spread over the disc, not bunched at the middle).
Vec2 randomInDisc(Vec2 center, float radius, Rng& rng) {
    float a = rng.unit() * kTwoPi, r = std::sqrt(rng.unit()) * radius;
    return {center.x + std::cos(a) * r, center.y + std::sin(a) * r};
}
}

int CampSpawner::capacity(const SpawnTuning& t) const {
    float mult = m_def.swarmCapMult;                 // an explicit value on the camp wins (guards use 1)
    if (mult < 0) mult = (t.capMultFromZone && m_def.zoneId > 0) ? static_cast<float>(m_def.zoneId) : t.swarmCapMult;
    return std::max(m_def.maxMobs, static_cast<int>(std::floor(static_cast<float>(m_def.maxMobs) * mult)));
}

void CampSpawner::onPlayerKill(const SpawnTuning& t) {
    if (m_alive > 0) --m_alive;
    if (m_real  > 0) --m_real;
    m_pending += m_def.swarmMultiplier >= 0 ? m_def.swarmMultiplier : t.swarmMultiplier;
}

void CampSpawner::onLost() {
    if (m_alive > 0) --m_alive;
    if (m_real  > 0) --m_real;
    m_pending += 1;
}

void CampSpawner::warCasualties(int n, const SpawnTuning& t) {
    if (m_awake || n <= 0) return;
    n = std::min(n, m_alive);
    m_alive -= n;
    m_pending += n * (m_def.swarmMultiplier >= 0 ? m_def.swarmMultiplier : t.swarmMultiplier);
    m_pending = std::min(m_pending, std::max(0, capacity(t) - m_alive));
}

int CampSpawner::rest() {
    int removed = m_real;
    m_real = 0;
    m_alive = m_def.maxMobs;
    m_pending = 0;
    m_timer = 0.0f;
    m_eliteCount = 0;
    return removed;
}

void CampSpawner::settleSwarm(const SpawnTuning& t) {
    int room = std::max(0, capacity(t) - m_alive);
    int n = std::min(m_pending, room);
    m_alive += n; m_pending -= n;
    m_pending = std::min(m_pending, std::max(0, capacity(t) - m_alive));
}

std::vector<SpawnRequest> CampSpawner::update(float dt, Vec2 player, const SpawnTuning& t,
                                              const ISpawnMap& map, Rng& rng, int campIndex) {
    std::vector<SpawnRequest> out;

    // Far away: the camp is "virtual". Its owed swarm spawns still happen on schedule, just without mobs.
    if (length(player - m_def.pos) > t.activateTiles * t.tileSize) {
        if (m_awake) { m_awake = false; m_real = 0; }            // the game removes the real mobs
        m_timer += dt;
        if (m_timer >= interval(t)) { m_timer = 0.0f; settleSwarm(t); }
        return out;
    }
    m_awake = true;

    const float minDist = t.minPlayerDistTiles * t.tileSize;
    // Tries to put one mob on the map. Returns false if there is no legal spot right now.
    auto place = [&]() -> bool {
        for (int tries = 0; tries < t.placementTries; ++tries) {
            Vec2 spot = m_def.fixedPost ? m_def.pos : randomInDisc(m_def.pos, m_def.radiusPx, rng);
            if (!map.walkable(spot) || map.inNoSpawnZone(spot)) continue;
            if (!m_def.fixedPost && length(spot - player) < minDist) continue;
            float eliteShare = m_alive > 0 ? std::min(1.0f, static_cast<float>(m_eliteCount) / static_cast<float>(m_alive)) : 0.0f;
            bool elite = m_eliteCount > 0 && rng.unit() < eliteShare;
            int level = elite ? m_eliteLevel : rng.range(m_def.minLevel, m_def.maxLevel);
            out.push_back({campIndex, -1, m_def.unit, level, spot, m_def.faction, false, 0.0f, m_def.pos});
            ++m_real;
            return true;
        }
        return false;
    };

    // 1. Bring the virtual mobs to life (first visit, after a rest, or after the war changed the numbers).
    while (m_real < m_alive) if (!place()) break;

    // 2. Owed swarm spawns arrive on the camp's interval.
    m_timer += dt;
    if (m_timer >= interval(t)) {
        m_timer = 0.0f;
        int room = std::max(0, capacity(t) - m_alive);
        int n = std::min(m_pending, room);
        for (int i = 0; i < n; ++i) {
            ++m_alive;                                           // counted first so the elite share is right
            if (!place()) { --m_alive; break; }                  // no legal spot: stays owed, tries next time
            --m_pending;
        }
        m_pending = std::min(m_pending, std::max(0, capacity(t) - m_alive));
    }
    return out;
}

void WorldSpawns::setPoints(std::vector<WorldSpawnPoint> points) {
    m_points = std::move(points);
    m_state.assign(m_points.size(), State::Empty);
}

int WorldSpawns::aliveCount() const {
    return static_cast<int>(std::count(m_state.begin(), m_state.end(), State::Alive));
}

std::vector<SpawnRequest> WorldSpawns::populate(Rng& rng) {
    std::vector<SpawnRequest> out;
    for (size_t i = 0; i < m_points.size(); ++i) {
        if (m_state[i] != State::Empty) continue;
        const WorldSpawnPoint& p = m_points[i];
        out.push_back({-1, static_cast<int>(i), p.unit, rng.range(p.minLevel, p.maxLevel), p.pos, p.faction, p.roam, p.leashPx, p.pos});
        m_state[i] = State::Alive;
    }
    return out;
}

void WorldSpawns::onKilled(int pointIndex) {
    if (pointIndex >= 0 && static_cast<size_t>(pointIndex) < m_state.size() && m_state[pointIndex] == State::Alive)
        m_state[pointIndex] = State::Killed;
}

std::vector<int> WorldSpawns::reset() {
    std::vector<int> stillAlive;
    for (size_t i = 0; i < m_state.size(); ++i) {
        if (m_state[i] == State::Alive) stillAlive.push_back(static_cast<int>(i));
        m_state[i] = State::Empty;
    }
    return stillAlive;
}
