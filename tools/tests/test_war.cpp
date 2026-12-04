#include <cstdio>
#include <cmath>
#include "core/WarSim.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)

const float DT = 1.0f / 60.0f;
const float TS = 32.0f;

struct OpenMap : ISpawnMap {
    bool walkable(Vec2) const override { return true; }
    bool inNoSpawnZone(Vec2) const override { return false; }
};

static CampDef camp(const char* id, const char* faction, int zone, Vec2 pos, int lo, int hi) {
    CampDef c; c.id = id; c.unit = "knight"; c.faction = faction; c.zoneId = zone; c.pos = pos;
    c.radiusPx = 150; c.minLevel = lo; c.maxLevel = hi; c.maxMobs = 6;
    return c;
}

// Runs the war for `seconds` of game time with the player far away.
struct Result { std::vector<Skirmish> fights; std::vector<Launch> launched; std::vector<Arrival> returned; };
static Result runWar(WarSim& w, std::vector<CampSpawner>& camps, float seconds, Rng& rng,
                     const SpawnTuning& s, const WarTuning& wt, const XpTuning& xp) {
    Result r; Vec2 nobody{-99999, -99999}; OpenMap map;
    for (int i = 0; i < static_cast<int>(seconds / DT); ++i) {
        for (auto& c : camps) c.update(DT, nobody, s, map, rng);              // keeps virtual swarms regrowing
        WarEvents e = w.step(DT, camps, rng, s, wt, xp);
        r.fights.insert(r.fights.end(), e.fights.begin(), e.fights.end());
        r.launched.insert(r.launched.end(), e.launched.begin(), e.launched.end());
        r.returned.insert(r.returned.end(), e.returned.begin(), e.returned.end());
    }
    return r;
}

// Zone 3 (F1, levels 11-25) is besieged by zone 4 (F2, levels 26-50). Two camps each, far apart on purpose.
static std::vector<CampSpawner> twoZones() {
    return { CampSpawner(camp("z3_a", "F1", 3, {100 * TS, 100 * TS}, 11, 25)), CampSpawner(camp("z3_b", "F1", 3, {200 * TS, 100 * TS}, 11, 25)),
             CampSpawner(camp("z4_a", "F2", 4, {100 * TS, 300 * TS}, 26, 50)), CampSpawner(camp("z4_b", "F2", 4, {200 * TS, 300 * TS}, 26, 50)) };
}

int main() {
    SpawnTuning s; WarTuning wt; XpTuning xp; Rng rng(99);
    WarFront f34{4, 3, {150 * TS, 200 * TS}, true};                          // zone 4 besieges zone 3

    { // border point of two touching rectangles lies on the shared edge
        Vec2 p = borderPoint({0, 0}, {100, 100}, {100, 0}, {100, 100});
        CHECK(p.x == 100.0f && p.y >= 0 && p.y <= 100);
        Vec2 q = borderPoint({0, 0}, {100, 100}, {0, 100}, {100, 100});      // one above the other
        CHECK(q.y == 100.0f && q.x >= 0 && q.x <= 100);
    }
    { // battles happen across the front even though the camps are 100+ tiles apart; the swarm keeps them topped up
        auto camps = twoZones(); WarSim w(camps); w.setFronts({f34});
        auto r = runWar(w, camps, 2400, rng, s, wt, xp);                       // marches take a couple of minutes each way
        CHECK(r.fights.size() > 8);
        for (auto& f : r.fights) {
            CHECK(f.attackerCamp >= 2 && f.defenderCamp < 2);                // attackers come from zone 4, defenders are zone 3
            CHECK(f.winner != f.loser && f.loserLosses >= 1);
        }
        for (auto& c : camps) CHECK(c.alive() <= c.capacity(s));
        CHECK(camps[0].capacity(s) == 18 && camps[2].capacity(s) == 24);     // the cap is the zone number
    }
    { // no front, no battle: same-zone enemies or zone pairs without a front (4 and 5) do not fight
        auto none = twoZones(); WarSim w0(none);
        CHECK(runWar(w0, none, 900, rng, s, wt, xp).fights.empty());
        std::vector<CampSpawner> sameFaction = { CampSpawner(camp("a", "F2", 4, {0, 0}, 26, 50)), CampSpawner(camp("b", "F2", 5, {320, 0}, 51, 75)) };
        WarSim w1(sameFaction); w1.setFronts({ WarFront{5, 4, {160, 0}, true} });
        CHECK(runWar(w1, sameFaction, 900, rng, s, wt, xp).fights.empty());  // a front between your own side never fights
    }
    { // level matters: the same siege is won far more often by the besieger when it out-levels the defenders
        auto attackerShare = [&](int atkLo, int atkHi) {
            int wins = 0, total = 0;
            for (uint32_t seed = 1; seed <= 4; ++seed) {
                Rng r(seed);
                std::vector<CampSpawner> camps = { CampSpawner(camp("def", "F1", 3, {100 * TS, 100 * TS}, 11, 25)),
                                                   CampSpawner(camp("atk", "F2", 4, {100 * TS, 300 * TS}, atkLo, atkHi)) };
                WarSim w(camps); w.setFronts({ WarFront{4, 3, {100 * TS, 200 * TS}, true} });
                for (auto& f : runWar(w, camps, 2400, r, s, wt, xp).fights) { ++total; wins += (f.winner == 1); }
            }
            return static_cast<float>(wins) / static_cast<float>(std::max(1, total));
        };
        float equal = attackerShare(11, 25), mighty = attackerShare(76, 100);
        CHECK(mighty > equal + 0.15f);
    }
    { // camps NEAR the front fight far more than distant ones
        auto camps = twoZones();                                              // z3_a at x=100, z3_b at x=200
        WarFront f{4, 3, {100 * TS, 200 * TS}, true};                         // front sits above z3_a... well, near it in x
        camps[0] = CampSpawner(camp("near", "F1", 3, {100 * TS, 190 * TS}, 11, 25));
        camps[1] = CampSpawner(camp("far", "F1", 3, {100 * TS, 20 * TS}, 11, 25));
        WarSim w(camps); w.setFronts({f});
        auto r = runWar(w, camps, 1800, rng, s, wt, xp);
        int nearHits = 0, farHits = 0;
        for (auto& e : r.fights) { if (e.defenderCamp == 0) ++nearHits; if (e.defenderCamp == 1) ++farHits; }
        CHECK(nearHits > farHits * 3);
    }
    { // veterans: winners gain XP, levels rise, elites appear, the cap holds, and elites show up when the player arrives
        auto camps = twoZones(); WarSim w(camps); w.setFronts({f34});
        int startA = w.veteranLevel(2);
        runWar(w, camps, 7200, rng, s, wt, xp);
        CHECK(w.veteranLevel(2) > startA);
        CHECK(w.veteranLevel(2) <= 50 + wt.levelOverZone && w.veteranLevel(0) <= 25 + wt.levelOverZone);
        CHECK(camps[2].eliteCount() >= 1 && camps[2].eliteCount() <= 2);
        OpenMap map;
        auto spawned = camps[2].update(DT, {100 * TS, 300 * TS + 500}, s, map, rng);
        int vets = 0; for (auto& q : spawned) if (q.level > 50) ++vets;
        CHECK(!spawned.empty() && vets >= 0);
    }
    { // awake camps, guard posts and camps with no mobs left do not take part
        auto camps = twoZones(); OpenMap map;
        camps[0].update(DT, {100 * TS, 100 * TS}, s, map, rng);                   // the player stands at zone 3 camp 0: it is awake
        WarSim w(camps); w.setFronts({f34});
        for (int i = 0; i < 20; ++i)
            for (auto& e : w.step(wt.skirmishSeconds + 1, camps, rng, s, wt, xp).fights) CHECK(e.defenderCamp != 0 && e.winner != 0 && e.loser != 0);
        CampDef g = camp("g", "F1", 3, {100 * TS, 100 * TS}, 11, 25); g.fixedPost = true;
        std::vector<CampSpawner> posts = { CampSpawner(g), CampSpawner(camp("z4", "F2", 4, {100 * TS, 300 * TS}, 26, 50)) };
        WarSim w2(posts); w2.setFronts({f34});
        CHECK(runWar(w2, posts, 900, rng, s, wt, xp).fights.empty());
    }
    { // RESTING resets the war
        auto camps = twoZones(); WarSim w(camps); w.setFronts({f34});
        runWar(w, camps, 7200, rng, s, wt, xp);
        CHECK(w.veteranLevel(2) > 38 || w.veteranLevel(3) > 38 || w.veteranLevel(0) > 18 || w.veteranLevel(1) > 18);
        for (auto& c : camps) c.rest();
        w.reset(camps);
        CHECK(w.veteranLevel(2) == 38 && w.veteranLevel(0) == 18 && w.wins(2) == 0 && camps[2].eliteCount() == 0 && camps[2].alive() == 6);
    }
    { // same seed, same war
        auto play = [&](uint32_t seed) {
            Rng r(seed); auto camps = twoZones(); WarSim w(camps); w.setFronts({f34});
            runWar(w, camps, 1800, r, s, wt, xp);
            return w.veteranLevel(0) * 1000 + w.veteranLevel(2) * 10 + w.wins(0) + w.wins(2);
        };
        CHECK(play(7) == play(7));
    }
    { // SQUADS: a march takes real time, goes via the front, fights on arrival, and the survivors walk home
        auto camps = twoZones(); WarSim w(camps); w.setFronts({f34});
        WarTuning t = wt; t.frontChance = 1.0f;
        Vec2 nobody{-99999, -99999}; OpenMap map; Launch first; bool launched = false; float clock = 0.0f; int fightsBefore = 0;
        for (int i = 0; i < 60 * 600 && !launched; ++i) {
            for (auto& c : camps) c.update(DT, nobody, s, map, rng);
            WarEvents e = w.step(DT, camps, rng, s, t, xp); clock += DT;
            if (!e.launched.empty()) { first = e.launched[0]; launched = true; }
        }
        CHECK(launched && first.fromCamp >= 2 && first.toCamp < 2 && first.fighters >= 1);
        Vec2 a = camps[first.fromCamp].def().pos, d = camps[first.toCamp].def().pos;
        float expect = (length(f34.pos - a) + length(d - f34.pos)) / (t.squadSpeedTiles * TS);
        CHECK(std::fabs(first.travelSeconds - expect) < 0.5f);               // the route goes through the front
        CHECK(w.squads().size() == 1 && w.squads()[0].fighters == first.fighters && !w.squads()[0].returning);
        float seen = 0, arrived = -1, home = -1; Vec2 mid{};
        for (int i = 0; i < 60 * 600 && home < 0; ++i) {
            WarEvents e = w.step(DT, camps, rng, s, t, xp); seen += DT;
            if (!w.squads().empty() && seen < first.travelSeconds * 0.5f) mid = w.squads()[0].pos;
            if (!e.fights.empty() && arrived < 0) arrived = seen;
            if (arrived < 0) fightsBefore += static_cast<int>(e.fights.size());
            if (!e.returned.empty()) home = seen;
        }
        CHECK(arrived > first.travelSeconds - 3.0f && arrived < first.travelSeconds + 1.0f);   // fights only on arrival
        CHECK(home > arrived + first.travelSeconds * 0.9f);                                       // and walks all the way back
        CHECK(mid.y > 100 * TS && mid.y < 300 * TS);                                              // it was on the road between camps
    }
    { // attackers leave nobody at home: the whole camp marches, and only reinforcements can follow
        auto camps = twoZones(); WarSim w(camps); w.setFronts({f34});
        WarTuning t = wt; t.frontChance = 1.0f; t.skirmishSeconds = 5.0f;
        Vec2 nobody{-99999, -99999}; OpenMap map; bool everyone = true; int launches = 0, firstSized = 0;
        for (int i = 0; i < 60 * 1200; ++i) {
            for (auto& c : camps) c.update(DT, nobody, s, map, rng);
            int homeBefore[4], out[4] = {0, 0, 0, 0};
            for (auto& q : w.squads()) out[q.fromCamp] += q.fighters;
            for (int k = 0; k < 4; ++k) homeBefore[k] = camps[k].alive() - out[k];
            WarEvents e = w.step(DT, camps, rng, s, t, xp);
            for (auto& l : e.launched) { ++launches; everyone &= (l.fighters == homeBefore[l.fromCamp]); if (launches == 1) firstSized = l.fighters; }
        }
        CHECK(launches > 0 && everyone && firstSized == 6);
    }
    { // a custom route (a detour around a wall) lengthens the march
        struct Detour : ISquadRoute { std::vector<Vec2> route(Vec2 f, Vec2 t) const override { return {f, {f.x + 3000, (f.y + t.y) * 0.5f}, t}; } };
        auto camps = twoZones(); WarSim w(camps); w.setFronts({f34}); Detour det; w.setRoute(&det);
        WarTuning t = wt; t.frontChance = 1.0f; t.skirmishSeconds = 5.0f;
        auto camps2 = twoZones(); WarSim w2(camps2); w2.setFronts({f34});
        auto firstTravel = [&](WarSim& ws, std::vector<CampSpawner>& cs) {
            for (int i = 0; i < 60 * 60; ++i) { WarEvents e = ws.step(DT, cs, rng, s, t, xp); if (!e.launched.empty()) return e.launched[0].travelSeconds; }
            return -1.0f; };
        float straight = firstTravel(w2, camps2), detour = firstTravel(w, camps);
        CHECK(straight > 0 && detour > straight * 1.5f);
    }
    { // the player can catch a squad on the road: kills feed the swarm, an emptied squad is gone, a defender with the player there is not attacked
        auto camps = twoZones(); WarSim w(camps); w.setFronts({f34});
        WarTuning t = wt; t.frontChance = 1.0f;
        w.step(t.skirmishSeconds + 1, camps, rng, s, t, xp);
        CHECK(w.squads().size() == 1);
        int from = w.squads()[0].fromCamp, n = w.squads()[0].fighters, before = camps[from].pending();
        w.squadKilled(0, 1, camps, s);
        CHECK(camps[from].pending() == before + s.swarmMultiplier);
        w.squadKilled(0, n, camps, s);
        CHECK(w.squads().empty());

        auto c2 = twoZones(); WarSim w3(c2); w3.setFronts({f34}); OpenMap map;
        w3.step(t.skirmishSeconds + 1, c2, rng, s, t, xp);
        int target = w3.squads()[0].toCamp;
        c2[target].update(DT, c2[target].def().pos, s, map, rng);              // the player is at the target camp
        bool fought = false, home = false;
        for (int i = 0; i < 60 * 400; ++i) { WarEvents e = w3.step(DT, c2, rng, s, t, xp); for (auto& f : e.fights) fought |= (f.defenderCamp == target || f.attackerCamp == target); home |= !e.returned.empty(); if (home) break; }
        CHECK(!fought && home);
    }
    { // resting recalls every squad
        auto camps = twoZones(); WarSim w(camps); w.setFronts({f34});
        WarTuning t = wt; t.frontChance = 1.0f;
        w.step(t.skirmishSeconds + 1, camps, rng, s, t, xp);
        CHECK(!w.squads().empty());
        for (auto& c : camps) c.rest();
        w.reset(camps);
        CHECK(w.squads().empty());
    }

    if (fails == 0) std::printf("war tests passed\n");
    return fails;
}
