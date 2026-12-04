#include "core/WarSim.h"
#include <algorithm>
#include <cmath>

namespace {
// A squad takes `share` of the fighters at home (1.0 = everyone: attackers leave nobody behind).
int squadSize(int home, float share) {
    if (home <= 0) return 0;
    return std::clamp(static_cast<int>(std::floor(home * share + 0.0001f)), 1, home);
}
}

Vec2 borderPoint(Vec2 aPos, Vec2 aSize, Vec2 bPos, Vec2 bSize) {
    auto clampTo = [](Vec2 p, Vec2 pos, Vec2 size) {
        return Vec2{std::clamp(p.x, pos.x, pos.x + size.x), std::clamp(p.y, pos.y, pos.y + size.y)};
    };
    Vec2 aCentre{aPos.x + aSize.x * 0.5f, aPos.y + aSize.y * 0.5f};
    Vec2 inB = clampTo(aCentre, bPos, bSize);        // the spot in B closest to A's centre
    Vec2 inA = clampTo(inB, aPos, aSize);            // the spot in A closest to that
    return {(inA.x + inB.x) * 0.5f, (inA.y + inB.y) * 0.5f};
}

WarSim::WarSim(const std::vector<CampSpawner>& camps) {
    for (const auto& c : camps) {
        CampWar w;
        w.baseLevel = std::max(1, (c.def().minLevel + c.def().maxLevel) / 2);
        w.vet.level = w.baseLevel;
        m_state.push_back(w);
    }
}

void WarSim::reset(std::vector<CampSpawner>& camps) {
    for (size_t i = 0; i < m_state.size(); ++i) {
        m_state[i].vet  = Progress{m_state[i].baseLevel, 0};
        m_state[i].wins = 0;
        if (i < camps.size()) camps[i].setElites(0, m_state[i].baseLevel);
    }
    m_fightTimer = 0.0f;
    m_squads.clear();
}

// Picks one camp of `zone` that can fight, favouring camps close to the front. Returns -1 if none can.
int WarSim::pickCamp(const std::vector<CampSpawner>& camps, int zone, const WarFront& f, Rng& rng,
                     const SpawnTuning& spawn, const WarTuning& war, int exclude, bool needHome) const {
    std::vector<int> ids; std::vector<float> weights; float total = 0.0f;
    for (size_t i = 0; i < camps.size(); ++i) {
        const CampSpawner& c = camps[i];
        if (static_cast<int>(i) == exclude || c.def().zoneId != zone || c.def().fixedPost) continue;
        if (c.def().faction.empty() || c.awake() || c.alive() <= 0) continue;
        if (needHome && squadSize(homeFighters(c, static_cast<int>(i)), war.squadShare) == 0) continue;   // nobody home to send
        float w = 1.0f;
        if (f.hasPos) {
            float tiles = length(c.def().pos - f.pos) / spawn.tileSize;
            float k = 1.0f + tiles / std::max(1.0f, war.frontFocusTiles);
            w = 1.0f / (k * k);                       // near the front counts far more than far away
        }
        ids.push_back(static_cast<int>(i)); weights.push_back(w); total += w;
    }
    if (ids.empty()) return -1;
    float roll = rng.unit() * total;
    for (size_t k = 0; k < ids.size(); ++k) { roll -= weights[k]; if (roll < 0) return ids[k]; }
    return ids.back();
}

int WarSim::homeFighters(const CampSpawner& camp, int index) const {
    int out = 0;
    for (const Squad& s : m_squads) if (s.fromCamp == index) out += s.fighters;
    return std::max(0, camp.alive() - out);
}


namespace {
float pathLength(const std::vector<Vec2>& p) {
    float len = 0.0f;
    for (size_t i = 1; i < p.size(); ++i) len += length(p[i] - p[i - 1]);
    return len;
}
Vec2 pointAlong(const std::vector<Vec2>& p, float d) {
    if (p.empty()) return {};
    for (size_t i = 1; i < p.size(); ++i) {
        float seg = length(p[i] - p[i - 1]);
        if (d <= seg || i + 1 == p.size()) {
            float t = seg > 0.0f ? std::min(1.0f, d / seg) : 1.0f;
            return {p[i - 1].x + (p[i].x - p[i - 1].x) * t, p[i - 1].y + (p[i].y - p[i - 1].y) * t};
        }
        d -= seg;
    }
    return p.back();
}
}

void WarSim::launch(int ia, int id, const WarFront& f, const std::vector<CampSpawner>& camps, const WarTuning& war,
                    const SpawnTuning& spawn, int fighters, WarEvents& ev) {
    Squad s; s.fromCamp = ia; s.toCamp = id; s.fighters = fighters;
    Vec2 a = camps[static_cast<size_t>(ia)].def().pos, d = camps[static_cast<size_t>(id)].def().pos;
    if (f.hasPos) {                                   // the march passes through the front
        s.path = m_route->route(a, f.pos);
        std::vector<Vec2> second = m_route->route(f.pos, d);
        s.path.insert(s.path.end(), second.begin() + (second.empty() ? 0 : 1), second.end());
    } else s.path = m_route->route(a, d);
    if (s.path.size() < 2) s.path = {a, d};
    s.length = pathLength(s.path); s.pos = a;
    float speed = std::max(0.1f, war.squadSpeedTiles) * spawn.tileSize;
    ev.launched.push_back({ia, id, fighters, s.length / speed});
    m_squads.push_back(std::move(s));
}

void WarSim::turnAround(Squad& sq) const {
    std::reverse(sq.path.begin(), sq.path.end());
    sq.returning = true; sq.travelled = 0.0f;
}

void WarSim::squadKilled(int index, int n, std::vector<CampSpawner>& camps, const SpawnTuning& spawn) {
    if (index < 0 || index >= static_cast<int>(m_squads.size()) || n <= 0) return;
    Squad& s = m_squads[static_cast<size_t>(index)];
    n = std::min(n, s.fighters);
    for (int i = 0; i < n; ++i) camps[static_cast<size_t>(s.fromCamp)].onPlayerKill(spawn);
    s.fighters -= n;
    if (s.fighters <= 0) m_squads.erase(m_squads.begin() + index);
}

// The squad has reached the enemy camp.
void WarSim::fight(Squad& sq, std::vector<CampSpawner>& camps, Rng& rng, const SpawnTuning& spawn,
                   const WarTuning& war, const XpTuning& xp, WarEvents& ev) {
    int ia = sq.fromCamp, id = sq.toCamp;
    CampSpawner& atk = camps[static_cast<size_t>(ia)]; CampSpawner& def = camps[static_cast<size_t>(id)];
    if (def.awake() || def.alive() <= 0) { turnAround(sq); return; }            // the player is there, or nobody is: go home

    int atkFighters = sq.fighters, defFighters = def.alive();
    float atkPower = static_cast<float>(atkFighters) * (war.levelBias + static_cast<float>(m_state[static_cast<size_t>(ia)].vet.level));
    float defPower = static_cast<float>(defFighters) * (war.levelBias + static_cast<float>(m_state[static_cast<size_t>(id)].vet.level)) * war.defenderBonus;
    bool atkWins = rng.unit() < atkPower / (atkPower + defPower);

    int w = atkWins ? ia : id, l = atkWins ? id : ia;
    int wFighters = atkWins ? atkFighters : defFighters, lFighters = atkWins ? defFighters : atkFighters;
    int loserLosses  = std::min(lFighters, std::max(1, static_cast<int>(std::lround(lFighters * war.loserCasualty))));
    int winnerLosses = std::min(wFighters, static_cast<int>(std::lround(wFighters * war.winnerCasualty)));
    camps[static_cast<size_t>(w)].warCasualties(winnerLosses, spawn);
    camps[static_cast<size_t>(l)].warCasualties(loserLosses, spawn);
    sq.fighters -= atkWins ? winnerLosses : loserLosses;                          // the squad's own dead

    auto award = [&](int who, int victim, int kills, bool won) {
        CampWar& s = m_state[static_cast<size_t>(who)];
        XpTuning t = xp;
        t.levelCap = std::min(war.maxLevel, camps[static_cast<size_t>(who)].def().maxLevel + war.levelOverZone);
        if (s.vet.level < t.levelCap) addXp(s.vet, static_cast<long long>(kills) * killXp(m_state[static_cast<size_t>(victim)].vet.level, war.warXpWeight, xp), t);
        if (won) ++s.wins;
        int eliteCap = std::max(1, (camps[static_cast<size_t>(who)].def().maxMobs + 2) / 3);
        int elites   = std::min(eliteCap, s.wins / std::max(1, war.winsPerElite));
        camps[static_cast<size_t>(who)].setElites(elites, s.vet.level);
    };
    award(w, l, loserLosses, true);
    award(l, w, winnerLosses, false);
    ev.fights.push_back({ia, id, w, l, winnerLosses, loserLosses});
    (void)atk;
    if (sq.fighters > 0) turnAround(sq);                                          // survivors walk home
}

WarEvents WarSim::step(float dt, std::vector<CampSpawner>& camps, Rng& rng, const SpawnTuning& spawn,
                       const WarTuning& war, const XpTuning& xp) {
    WarEvents ev;

    // ---- squads on the road ----
    float speed = std::max(0.1f, war.squadSpeedTiles) * spawn.tileSize;
    for (size_t i = 0; i < m_squads.size();) {
        Squad& s = m_squads[i];
        s.travelled += speed * dt;
        if (s.travelled >= s.length) {
            s.pos = s.path.back();
            if (s.returning) {
                ev.returned.push_back({s.fromCamp, s.fighters});
                m_squads.erase(m_squads.begin() + static_cast<long>(i));
                continue;
            }
            fight(s, camps, rng, spawn, war, xp, ev);
            if (s.fighters <= 0) { m_squads.erase(m_squads.begin() + static_cast<long>(i)); continue; }
        } else s.pos = pointAlong(s.path, s.travelled);
        ++i;
    }

    // ---- new marches along the fronts ----
    m_fightTimer += dt;
    if (m_fightTimer >= war.skirmishSeconds) {
        m_fightTimer = 0.0f;
        for (const WarFront& f : m_fronts) {
            if (rng.unit() >= war.frontChance) continue;
            int ia = pickCamp(camps, f.attackerZone, f, rng, spawn, war, -1, true);
            int id = pickCamp(camps, f.defenderZone, f, rng, spawn, war, ia, false);
            if (ia < 0 || id < 0) continue;
            if (camps[static_cast<size_t>(ia)].def().faction == camps[static_cast<size_t>(id)].def().faction) continue;
            const CampSpawner& atk = camps[static_cast<size_t>(ia)];
            int fighters = squadSize(homeFighters(atk, ia), war.squadShare);
            if (fighters <= 0) continue;
            launch(ia, id, f, camps, war, spawn, fighters, ev);
        }
    }
    return ev;
}
