#include <cstdio>
#include <cmath>
#include "core/Perception.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)

const float TS = 32.0f;
const float DT = 1.0f / 60.0f;

// A map with a sight-blocking wall in tile column 20 (x pixels 640..672) and nothing else.
struct FakeMap : ISightMap {
    bool wall = true;
    bool blocksSight(int tx, int) const override { return wall && tx == 20; }
};

int main() {
    FakeMap map; SenseParams p;   // defaults: sight 8 tiles, 120 degree cone, hear 3 tiles, delay 1.0s

    { // line of sight
        CHECK(hasLineOfSight({0, 100}, {500, 100}, map, TS));       // wall not in the way
        CHECK(!hasLineOfSight({500, 100}, {800, 100}, map, TS));    // wall between
        FakeMap open; open.wall = false;
        CHECK(hasLineOfSight({500, 100}, {800, 100}, open, TS));
    }
    Vec2 mob{300, 100};
    { // sees a player straight ahead inside range, at once
        Awareness a({1, 0});
        a.update(DT, mob, {300 + 7 * TS, 100}, p, map, TS);
        CHECK(a.state() == AwareState::Chasing && a.takeSpottedEvent() && !a.takeSpottedEvent());
    }
    { // too far, or outside the cone, is not seen
        Awareness a({1, 0});
        a.update(DT, mob, {300 + 9 * TS, 100}, p, map, TS);
        CHECK(a.state() == AwareState::Idle);
        Awareness b({1, 0});
        b.update(DT, mob, {300, 100 + 6 * TS}, p, map, TS);          // 90 degrees off: outside a 120 cone
        CHECK(b.state() == AwareState::Idle);
    }
    { // a wall blocks sight
        FakeMap w; Awareness a({1, 0});
        a.update(DT, {500, 100}, {800, 100}, p, w, TS);
        CHECK(a.state() == AwareState::Idle);
    }
    { // SNEAKING UP FROM BEHIND: the player enters hearing range, walks in at 150 px/s and reaches
      // melee distance (40 px) BEFORE the mob turns around.
        Awareness a({1, 0});                                         // mob faces right, player is behind it (left)
        Vec2 player{mob.x - 95.0f, 100};                             // just inside 3 tiles (96 px)
        float t = 0; bool turned = false;
        while (length(player - mob) > 40.0f) {
            player.x += 150.0f * DT; t += DT;
            a.update(DT, mob, player, p, map, TS);
            if (a.state() != AwareState::Idle) turned = true;
        }
        CHECK(!turned && a.state() == AwareState::Idle);
        CHECK(t < p.hearDelay);                                      // got there with time to spare
    }
    { // a player who lingers in earshot is noticed after the delay, then the mob turns and SEES them
        Awareness a({1, 0}); Vec2 player{mob.x - 80.0f, 100};
        for (int i = 0; i < 50; ++i) a.update(DT, mob, player, p, map, TS);   // ~0.83s: still has its back turned
        CHECK(a.state() == AwareState::Idle);
        for (int i = 0; i < 20; ++i) a.update(DT, mob, player, p, map, TS);   // past 1.0s
        CHECK(a.facing().x < -0.99f);                                // now facing the player
        a.update(DT, mob, player, p, map, TS);
        CHECK(a.state() == AwareState::Chasing);
    }
    { // hearing fades if the player backs off
        Awareness a({1, 0});
        for (int i = 0; i < 40; ++i) a.update(DT, mob, {mob.x - 80, 100}, p, map, TS);   // 0.67s of noise
        for (int i = 0; i < 60; ++i) a.update(DT, mob, {mob.x - 300, 100}, p, map, TS);  // a second away
        for (int i = 0; i < 40; ++i) a.update(DT, mob, {mob.x - 80, 100}, p, map, TS);   // back again: timer restarted
        CHECK(a.state() == AwareState::Idle);
    }
    { // running is louder: heard from 4 tiles at scale 1.5, but not when walking
        Awareness walk({1, 0}), run({1, 0}); Vec2 player{mob.x - 4 * TS, 100};
        for (int i = 0; i < 90; ++i) { walk.update(DT, mob, player, p, map, TS, 1.0f); run.update(DT, mob, player, p, map, TS, 1.5f); }
        CHECK(walk.state() == AwareState::Idle && run.state() != AwareState::Idle);
    }
    { // losing sight -> searching -> gives up -> idle
        Awareness a({1, 0});
        a.update(DT, mob, {mob.x + 5 * TS, 100}, p, map, TS);
        CHECK(a.state() == AwareState::Chasing);
        Vec2 gone{mob.x + 20 * TS, 100};                             // far out of sight and hearing
        a.update(DT, mob, gone, p, map, TS);
        CHECK(a.state() == AwareState::Searching && a.lastKnown().x > mob.x);
        for (int i = 0; i < 250; ++i) a.update(DT, mob, gone, p, map, TS);   // ~4.2s > 4s
        CHECK(a.state() == AwareState::Idle);
    }
    { // a warning from another mob: idle mob starts searching after the delay, at the spot given
        Awareness a({1, 0});
        a.alertTo({123, 456}, 0.3f);
        for (int i = 0; i < 10; ++i) a.update(DT, mob, {5000, 5000}, p, map, TS);
        CHECK(a.state() == AwareState::Idle);
        for (int i = 0; i < 20; ++i) a.update(DT, mob, {5000, 5000}, p, map, TS);
        CHECK(a.state() == AwareState::Searching && a.lastKnown().x == 123.0f);
    }
    { // ALERT CHAIN: mobs in a line 5 tiles apart, each warns 6 tiles; group 1 is the camp
        std::vector<AlertNode> m;
        for (int i = 0; i < 4; ++i) m.push_back({{i * 5 * TS, 0}, 6 * TS, 1, false});
        m.push_back({{15 * TS + 12 * TS, 0}, 6 * TS, 1, false});     // 12 tiles beyond the last: out of reach
        m.push_back({{2.5f * TS, 0}, 6 * TS, 2, false});             // different group, right in the middle
        auto r = propagateAlert(m, 0);
        CHECK(r.size() == 3);
        CHECK(r[0].index == 1 && r[0].hops == 1);
        CHECK(r[1].index == 2 && r[1].hops == 2);                    // reached only THROUGH mob 1
        CHECK(r[2].index == 3 && r[2].hops == 3);
        for (auto& x : r) CHECK(x.index != 4 && x.index != 5);
    }
    { // already-aware mobs are skipped, and the source is never in the result
        std::vector<AlertNode> m = {{{0, 0}, 6 * TS, 1, false}, {{3 * TS, 0}, 6 * TS, 1, true}, {{6 * TS, 0}, 6 * TS, 1, false}};
        auto r = propagateAlert(m, 0);
        CHECK(r.size() == 1 && r[0].index == 2 && r[0].hops == 1);   // mob 2 is within 6 tiles of mob 0 directly
        CHECK(propagateAlert(m, 9).empty() && propagateAlert(m, -1).empty());
    }

    if (fails == 0) std::printf("perception tests passed\n");
    return fails;
}
