#include <cstdio>
#include <cmath>
#include "core/Spawner.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)

const float DT = 1.0f / 60.0f;

// Fake map: everything is walkable except a no-spawn circle (like an allied camp's safe area).
struct FakeMap : ISpawnMap {
    bool  everythingBlocked = false;
    Vec2  safeCentre{0, 0};
    float safeRadius = 0.0f;
    bool walkable(Vec2) const override { return !everythingBlocked; }
    bool inNoSpawnZone(Vec2 p) const override { return safeRadius > 0 && length(p - safeCentre) <= safeRadius; }
};

static CampDef makeCamp() {
    CampDef c; c.id = "camp"; c.unit = "knight"; c.faction = "F1"; c.zoneId = 3;
    c.pos = {5000, 5000}; c.radiusPx = 200; c.minLevel = 11; c.maxLevel = 25; c.maxMobs = 6;
    return c;
}
// Runs the camp for `seconds`, collecting everything it spawns.
static std::vector<SpawnRequest> run(CampSpawner& c, float seconds, Vec2 player, const SpawnTuning& t, const FakeMap& m, Rng& r) {
    std::vector<SpawnRequest> all;
    for (int i = 0; i < static_cast<int>(seconds / DT); ++i) { auto s = c.update(DT, player, t, m, r); all.insert(all.end(), s.begin(), s.end()); }
    return all;
}

int main() {
    SpawnTuning t; FakeMap map; Rng rng(42);
    const Vec2 near{5000, 5000 + 600};        // 600 px from the camp: awake
    const Vec2 far{5000, 5000 + 40 * 32.0f * 3}; // way beyond the activation range

    { // first activation fills the camp: maxMobs, levels in band, positions in radius, not on top of the player
        CampSpawner c(makeCamp());
        auto s = c.update(DT, near, t, map, rng);
        CHECK(s.size() == 6 && c.alive() == 6);
        for (auto& r : s) {
            CHECK(r.unit == "knight" && r.level >= 11 && r.level <= 25);
            CHECK(length(r.pos - Vec2{5000, 5000}) <= 200.1f);
            CHECK(length(r.pos - near) >= t.minPlayerDistTiles * t.tileSize - 0.1f);
        }
    }
    { // a camp the player is far from does nothing, then wakes up when they come close
        CampSpawner c(makeCamp());
        CHECK(run(c, 30, far, t, map, rng).empty());
        CHECK(c.update(DT, near, t, map, rng).size() == 6);
    }
    { // THE SWARM: one kill -> two spawns, but only at the next interval, not instantly
        CampSpawner c(makeCamp()); c.update(DT, near, t, map, rng);
        c.onPlayerKill(t);
        CHECK(c.alive() == 5 && c.pending() == 2);
        CHECK(run(c, 10, near, t, map, rng).empty());           // before the 20 s interval
        auto s = run(c, 11, near, t, map, rng);                 // past it
        CHECK(s.size() == 2 && c.alive() == 7 && c.pending() == 0);
    }
    { // three kills -> six spawns
        CampSpawner c(makeCamp()); c.update(DT, near, t, map, rng);
        c.onPlayerKill(t); c.onPlayerKill(t); c.onPlayerKill(t);
        CHECK(run(c, 21, near, t, map, rng).size() == 6 && c.alive() == 9);
    }
    { // the cap: a camp of 6 never holds more than 18, however much the player kills
        CampSpawner c(makeCamp()); c.update(DT, near, t, map, rng);
        CHECK(c.capacity(t) == 18);   // zone 3 camp: x3
        for (int cycle = 0; cycle < 30; ++cycle) {
            for (int k = 0; k < 4 && c.alive() > 0; ++k) c.onPlayerKill(t);
            run(c, 21, near, t, map, rng);
            CHECK(c.alive() <= 18);
        }
        CHECK(c.alive() == 18);                                 // and it did grow to the cap
        CHECK(c.pending() == 0);                                // extra owed spawns were dropped, not banked
    }
    { // RESTING resets everything: the game removes the real mobs, the camp goes back to its normal
      // population (made fresh when the player is near), nothing stays owed, veterans are gone
        CampSpawner c(makeCamp()); c.update(DT, near, t, map, rng);
        for (int cycle = 0; cycle < 4; ++cycle) { c.onPlayerKill(t); c.onPlayerKill(t); run(c, 21, near, t, map, rng); }
        c.setElites(2, 40);
        CHECK(c.alive() > 6);
        int removed = c.rest();
        CHECK(removed > 6 && c.alive() == 6 && c.real() == 0 && c.pending() == 0 && c.eliteCount() == 0);
        auto fresh = c.update(DT, near, t, map, rng);
        CHECK(fresh.size() == 6 && c.alive() == 6 && c.real() == 6);
        for (auto& r : fresh) CHECK(r.level >= 11 && r.level <= 25);
        // a camp that was cleared out refills fully after a rest
        CampSpawner d(makeCamp()); d.update(DT, near, t, map, rng);
        for (int i = 0; i < 6; ++i) d.onPlayerKill(t);
        CHECK(d.alive() == 0 && d.rest() == 0);
        CHECK(d.update(DT, near, t, map, rng).size() == 6 && d.alive() == 6);
    }
    { // a mob that died some other way is replaced one for one, no swarm
        CampSpawner c(makeCamp()); c.update(DT, near, t, map, rng);
        c.onLost();
        CHECK(run(c, 21, near, t, map, rng).size() == 1 && c.alive() == 6);
    }
    { // no-spawn zone (an allied camp's safe area): nothing ever lands in it; if there is NO legal spot,
      // the spawns stay owed and happen once there is
        FakeMap safe; safe.safeCentre = {5000, 5000}; safe.safeRadius = 120;   // covers part of the 200 px radius
        CampSpawner c(makeCamp());
        auto s = c.update(DT, near, t, safe, rng);
        for (auto& r : s) CHECK(length(r.pos - safe.safeCentre) > 120.0f);
        FakeMap blocked; blocked.everythingBlocked = true;
        CampSpawner d(makeCamp());
        CHECK(d.update(DT, near, t, blocked, rng).empty() && d.alive() == 6 && d.real() == 0);
        CHECK(run(d, 1, near, t, map, rng).size() == 6);                       // the map opens up: they all appear
    }
    { // a guard post: exactly at its spot, one at a time, respawn on its timer, no swarm, ignores the player
        CampDef g = makeCamp(); g.id = "guard"; g.unit = "ally_knight"; g.fixedPost = true; g.radiusPx = 0;
        g.maxMobs = 1; g.minLevel = g.maxLevel = 30; g.intervalSeconds = 60; g.swarmMultiplier = 1; g.swarmCapMult = 1.0f;
        CampSpawner c(g);
        Vec2 onTop{5000, 5000};                                 // player standing right on the post
        auto s = c.update(DT, onTop, t, map, rng);
        CHECK(s.size() == 1 && s[0].pos.x == 5000 && s[0].pos.y == 5000 && s[0].level == 30);
        c.onPlayerKill(t);
        CHECK(run(c, 50, onTop, t, map, rng).empty());
        CHECK(run(c, 11, onTop, t, map, rng).size() == 1 && c.alive() == 1);
        c.onPlayerKill(t);                                      // killed again: still just 1 comes back
        CHECK(run(c, 61, onTop, t, map, rng).size() == 1 && c.capacity(t) == 1);
    }
    { // same seed, same results
        Rng a(7), b(7); CampSpawner c1(makeCamp()), c2(makeCamp());
        auto s1 = c1.update(DT, near, t, map, a), s2 = c2.update(DT, near, t, map, b);
        bool same = s1.size() == s2.size();
        for (size_t i = 0; same && i < s1.size(); ++i) same = s1[i].pos.x == s2[i].pos.x && s1[i].level == s2[i].level;
        CHECK(same);
    }
    { // the cap multiplier is the ZONE NUMBER: a 6-mob camp holds 18 in zone 3 and 36 in zone 6
        CampDef z3 = makeCamp(); z3.zoneId = 3;
        CampDef z6 = makeCamp(); z6.zoneId = 6;
        CampDef z2 = makeCamp(); z2.zoneId = 2;
        CHECK(CampSpawner(z3).capacity(t) == 18 && CampSpawner(z6).capacity(t) == 36 && CampSpawner(z2).capacity(t) == 12);
        CampDef over = makeCamp(); over.zoneId = 6; over.swarmCapMult = 1.5f;     // an explicit value wins
        CHECK(CampSpawner(over).capacity(t) == 9);
        SpawnTuning old = t; old.capMultFromZone = false;                          // switched off: the fallback x3
        CHECK(CampSpawner(z6).capacity(old) == 18);
        // and a zone 6 camp really does grow past the old limit
        CampSpawner c(z6); c.update(DT, near, t, map, rng);
        for (int cycle = 0; cycle < 12; ++cycle) { for (int k = 0; k < 6 && c.alive() > 0; ++k) c.onPlayerKill(t); run(c, 21, near, t, map, rng); }
        CHECK(c.alive() > 18 && c.alive() <= 36);
    }
    { // OPEN-WORLD spawns are fixed points that fill at the start and again after a rest
        WorldSpawns w;
        w.setPoints({ {"a", "knight", 2, {100, 100}, 3, 10}, {"b", "rogue_archer", 2, {900, 100}, 3, 10}, {"c", "knight", 3, {100, 900}, 11, 25} });
        auto s = w.populate(rng);
        CHECK(s.size() == 3 && w.aliveCount() == 3);
        CHECK(s[0].pos.x == 100 && s[1].unit == "rogue_archer" && s[2].pointIndex == 2 && s[2].campIndex == -1);
        CHECK(s[2].level >= 11 && s[2].level <= 25 && s[0].level >= 3 && s[0].level <= 10);
        CHECK(w.populate(rng).empty());                         // nothing is missing, so nothing new appears
        w.onKilled(1);
        CHECK(w.aliveCount() == 2 && w.populate(rng).empty());  // a killed mob stays dead: no trickle, no respawn timer
        auto stillThere = w.reset();                            // REST: the survivors are removed...
        CHECK(stillThere.size() == 2 && stillThere[0] == 0 && stillThere[1] == 2 && w.aliveCount() == 0);
        CHECK(w.populate(rng).size() == 3 && w.aliveCount() == 3);   // ...and every point gets a fresh mob
        w.onKilled(-1); w.onKilled(99);                         // bad indexes are harmless
        CHECK(w.aliveCount() == 3);
    }

    { // WILDLIFE points: faction, stationary or roving with a leash, and the home spot all reach the game
        WorldSpawns w;
        WorldSpawnPoint still{"s", "wild_bear", 2, {100, 100}, 3, 10};
        WorldSpawnPoint rover{"r", "wild_eagle", 4, {500, 500}, 10, 10};
        rover.roam = true; rover.leashPx = 256.0f;
        WorldSpawnPoint other{"o", "knight", 3, {900, 900}, 11, 25}; other.faction = "F1";
        w.setPoints({still, rover, other});
        auto s = w.populate(rng);
        CHECK(s.size() == 3 && s[0].faction == "wildlife" && !s[0].roam);
        CHECK(s[1].roam && s[1].leashPx == 256.0f && s[1].home.x == 500 && s[1].level == 10);   // fixed level outside zone 2
        CHECK(s[2].faction == "F1");
    }
    { // camp mobs carry their camp's faction and never roam
        CampSpawner c(makeCamp());
        auto s = c.update(DT, near, t, map, rng);
        CHECK(!s.empty() && s[0].faction == makeCamp().faction && !s[0].roam && s[0].home.x == makeCamp().pos.x);
    }

    { // VIRTUAL camps: while the player is away the population is only a number; it still regrows its swarm
        CampSpawner c(makeCamp());
        CHECK(c.alive() == 6 && c.real() == 0);                  // a fresh camp already "has" its mobs
        c.warCasualties(3, t);                                   // the war kills 3: alive 3, 6 owed (swarm x2)
        CHECK(c.alive() == 3 && c.pending() == 6);
        run(c, 21, far, t, map, rng);                            // one interval passes while away
        CHECK(c.alive() == 9 && c.pending() == 0 && c.real() == 0);
        auto s = c.update(DT, near, t, map, rng);                // the player arrives: all 9 appear at once
        CHECK(s.size() == 9 && c.real() == 9 && c.awake());
        c.warCasualties(3, t);                                   // an awake camp is not touched by the war
        CHECK(c.alive() == 9);
        c.update(DT, far, t, map, rng);                          // the player leaves: the mobs go back to being a number
        CHECK(!c.awake() && c.real() == 0 && c.alive() == 9);
    }
    { // veterans: when every mob is elite, every new spawn comes in at the elite level
        CampSpawner c(makeCamp());
        c.setElites(6, 60);
        auto s = c.update(DT, near, t, map, rng);
        CHECK(s.size() == 6);
        for (auto& r : s) CHECK(r.level == 60);
    }

    if (fails == 0) std::printf("spawner tests passed\n");
    return fails;
}
