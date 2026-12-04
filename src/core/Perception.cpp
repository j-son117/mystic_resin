#include "core/Perception.h"
#include <cmath>
#include <algorithm>
#include <queue>

bool hasLineOfSight(Vec2 from, Vec2 to, const ISightMap& map, float tileSize) {
    Vec2  d    = to - from;
    float dist = length(d);
    if (dist < 1e-3f) return true;
    const float step = tileSize * 0.25f;                         // sample the line every quarter tile
    const int   n    = static_cast<int>(dist / step);
    for (int i = 1; i <= n; ++i) {
        Vec2 p = from + d * (static_cast<float>(i) * step / dist);
        if (map.blocksSight(static_cast<int>(std::floor(p.x / tileSize)),
                            static_cast<int>(std::floor(p.y / tileSize)))) return false;
    }
    return true;
}

void Awareness::alertTo(Vec2 where, float delay) {
    if (m_state == AwareState::Chasing) return;                  // already looking right at the player
    m_alertPending = true;
    m_alertDelay   = std::max(0.0f, delay);
    m_alertWhere   = where;
}

void Awareness::update(float dt, Vec2 myPos, Vec2 playerPos, const SenseParams& p,
                       const ISightMap& map, float tileSize, float hearScale) {
    // 1. A warning from another mob arrives after its delay.
    if (m_alertPending) {
        m_alertDelay -= dt;
        if (m_alertDelay <= 0.0f) {
            m_alertPending = false;
            if (m_state == AwareState::Idle) {
                m_state     = AwareState::Searching;
                m_lastKnown = m_alertWhere;
                m_loseTimer = 0.0f;
            }
        }
    }

    Vec2  to   = playerPos - myPos;
    float dist = length(to);
    Vec2  dir  = normalized(to);

    // 2. Sight: inside range, inside the cone, and nothing in the way.
    bool canSee = false;
    if (dist <= p.sightTiles * tileSize) {
        float cosHalf = std::cos(p.fovDegrees * 0.5f * 3.14159265f / 180.0f);
        bool inCone = dist < 1e-3f || (m_facing.x * dir.x + m_facing.y * dir.y) >= cosHalf;
        canSee = inCone && hasLineOfSight(myPos, playerPos, map, tileSize);
    }

    if (canSee) {
        if (m_state != AwareState::Chasing) m_spotted = true;
        m_state     = AwareState::Chasing;
        m_lastKnown = playerPos;
        m_loseTimer = 0.0f;
        m_hearTimer = 0.0f;
        setFacing(dir);
        return;
    }

    // 3. Sight lost: a chasing mob drops to searching.
    if (m_state == AwareState::Chasing) { m_state = AwareState::Searching; m_loseTimer = 0.0f; }

    // 4. Hearing: a full circle, but an unaware mob reacts only after the delay.
    bool heard = dist <= p.hearTiles * hearScale * tileSize;
    if (heard) {
        if (m_state == AwareState::Searching) {
            setFacing(dir);                                       // already on guard: turns at once
            m_lastKnown = playerPos;
            m_loseTimer = 0.0f;
        } else {
            m_hearTimer += dt;
            if (m_hearTimer >= p.hearDelay) {
                setFacing(dir);                                   // it turns around; sight takes over next tick
                m_lastKnown = playerPos;
                m_state     = AwareState::Searching;
                m_loseTimer = 0.0f;
                m_hearTimer = 0.0f;
            }
        }
    } else {
        m_hearTimer = std::max(0.0f, m_hearTimer - dt);           // noise fades if the player moves away
    }

    // 5. Searching ends after the give-up time.
    if (m_state == AwareState::Searching) {
        m_loseTimer += dt;
        if (m_loseTimer >= p.giveUpSeconds) { m_state = AwareState::Idle; m_loseTimer = 0.0f; }
    }
}

std::vector<AlertResult> propagateAlert(const std::vector<AlertNode>& mobs, int source) {
    std::vector<AlertResult> out;
    if (source < 0 || static_cast<size_t>(source) >= mobs.size()) return out;

    std::vector<bool> reached(mobs.size(), false);
    reached[source] = true;
    std::queue<AlertResult> q;
    q.push({source, 0});

    while (!q.empty()) {
        AlertResult cur = q.front(); q.pop();
        const AlertNode& a = mobs[cur.index];
        for (size_t i = 0; i < mobs.size(); ++i) {
            if (reached[i] || mobs[i].aware || mobs[i].group != a.group) continue;
            if (length(mobs[i].pos - a.pos) > a.alertPx) continue;
            reached[i] = true;
            AlertResult r{static_cast<int>(i), cur.hops + 1};
            out.push_back(r);
            q.push(r);
        }
    }
    return out;
}
