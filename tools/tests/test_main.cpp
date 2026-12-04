#include <cstdio>
#include <cmath>
#include "Player.h"
#include "Projectile.h"
#include "Chest.h"

// Fake world: a solid wall tile column at x=10 (pixels 320..352), everything else open.
struct FakeWorld : IWorld {
    bool solidTile(int tx, int ty) const { (void)ty; return tx == 10; }
    bool boxBlocksMovement(float cx, float cy, float hw, float hh) const override {
        int x0 = (int)std::floor((cx - hw) / kTileSize), x1 = (int)std::floor((cx + hw) / kTileSize);
        int y0 = (int)std::floor((cy - hh) / kTileSize), y1 = (int)std::floor((cy + hh) / kTileSize);
        for (int y = y0; y <= y1; ++y) for (int x = x0; x <= x1; ++x) if (solidTile(x, y)) return true;
        return false;
    }
    bool pointBlocksProjectile(float x, float y) const override {
        return solidTile((int)std::floor(x / kTileSize), (int)std::floor(y / kTileSize));
    }
};

static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)

int main() {
    FakeWorld w;
    const float dt = 1.0f / 60.0f;

    { // diagonal is not faster than straight
        Player a, b; a.setPosition({100, 100}); b.setPosition({100, 100});
        InputState right; right.moveX = 1;
        InputState diag;  diag.moveX = 1; diag.moveY = 1;
        PlayerEvents ev;
        for (int i = 0; i < 30; ++i) { a.update(dt, right, w, ev); b.update(dt, diag, w, ev); }
        float da = length(a.position() - Vec2{100, 100}), db = length(b.position() - Vec2{100, 100});
        CHECK(std::fabs(da - db) < 0.5f);
    }
    { // wall stops us; sliding keeps Y moving; never enters the wall even with a huge dt
        Player p; p.setPosition({300, 100});
        InputState in; in.moveX = 1; in.moveY = 1; PlayerEvents ev;
        for (int i = 0; i < 120; ++i) p.update(dt, in, w, ev);
        CHECK(p.position().x + Player::kHalfW <= 320.0f);
        CHECK(p.position().y > 150.0f);
        Player q; q.setPosition({300, 100});
        InputState r; r.moveX = 1;
        q.update(1.0f, r, w, ev);               // one giant frame: 150 px
        CHECK(q.position().x + Player::kHalfW <= 320.0f);
    }
    { // action: slowed while attacking, hit fires once, can't re-aim mid swing
        Player p; p.setPosition({100, 100}); PlayerEvents ev;
        InputState in; in.melee = true; in.moveX = 1;
        p.update(dt, in, w, ev);
        CHECK(p.phase() == ActionPhase::Windup);
        in.melee = false; in.moveX = 0; in.moveY = -1;
        int hits = 0;
        bool aimLocked = true;
        for (int i = 0; i < 60; ++i) { ev.clear(); p.update(dt, in, w, ev); hits += (int)ev.melee.size();
            if (p.phase() != ActionPhase::None && p.aimDir().x < 0.9f) aimLocked = false; }
        CHECK(aimLocked);
        CHECK(hits == 1);
        CHECK(p.phase() == ActionPhase::None);
        CHECK(p.aimDir().y < -0.9f);             // after recovering, held Up turns us
    }
    { // projectile flies, then is stopped by wall (no tunnelling at high speed)
        ProjectileSystem ps; ps.spawn({{300, 100}, {2000, 0}, 4, 500, 1});
        ps.update(1.0f / 30.0f, w);              // would move 66 px in one go, wall is 20 px away
        CHECK(ps.all().empty());
        ProjectileSystem pr; pr.spawn({{100, 100}, {100, 0}, 4, 50, 1});
        for (int i = 0; i < 120; ++i) pr.update(dt, w);
        CHECK(pr.all().empty());                 // ran out of range
    }
    { // running: toggle on, faster; attack cancels it; toggle ignored mid-action
        Player a, b; a.setPosition({100, 100}); b.setPosition({100, 100}); PlayerEvents ev;
        InputState walk; walk.moveY = 1;
        InputState tog = walk; tog.toggleRun = true;
        b.update(dt, tog, w, ev);
        CHECK(b.isRunning());
        for (int i = 0; i < 29; ++i) { a.update(dt, walk, w, ev); b.update(dt, walk, w, ev); }
        a.update(dt, walk, w, ev);
        CHECK(b.position().y - 100.0f > (a.position().y - 100.0f) * 1.5f);
        InputState atk = walk; atk.melee = true;
        b.update(dt, atk, w, ev);
        CHECK(!b.isRunning());
        InputState t2 = walk; t2.toggleRun = true;
        b.update(dt, t2, w, ev);                  // still mid-action: ignored
        CHECK(!b.isRunning());
    }
    { // mouse aim
        Player p; p.setPosition({100, 100}); PlayerEvents ev;
        InputState in; in.mouseAim = true; in.mouseWorld = {100, 0};
        p.update(dt, in, w, ev);
        CHECK(p.aimDir().y < -0.99f);
    }
    { // chests: reach, nearest wins, opens exactly once
        ChestSystem cs;
        Chest a; a.id = "a"; a.pos = {100, 100}; a.closedTile = 178; cs.add(a);
        CHECK(cs.nearestOpenable({100, 300}) == -1);               // far away
        CHECK(cs.nearestOpenable({100, 164}) == -1);               // two tiles away: out of reach
        CHECK(cs.nearestOpenable({100, 140}) == 0);                // 40 px away: in reach
        CHECK(cs.nearestOpenable({132, 132}) == 0);                // diagonal neighbour (about 45 px): in reach
        const Chest* o = cs.tryOpenNear({100, 140});
        CHECK(o != nullptr && o->id == "a" && o->opened);
        CHECK(o->tile() == 179);                                   // open sprite is the tile after the closed one
        CHECK(cs.tryOpenNear({100, 100}) == nullptr);              // already open: nothing happens
        CHECK(cs.nearestOpenable({100, 100}) == -1);               // open chests are ignored
        CHECK(cs.open(0) == nullptr);                              // opening twice never gives a second reward
        CHECK(cs.open(-1) == nullptr && cs.open(99) == nullptr);   // bad indexes are safe
    }
    { // two chests close together: the nearer one wins
        ChestSystem cs;
        Chest a; a.id = "a"; a.pos = {100, 100}; cs.add(a);
        Chest b; b.id = "b"; b.pos = {120, 100}; cs.add(b);
        CHECK(cs.nearestOpenable({117, 100}) == 1);
        CHECK(cs.tryOpenNear({117, 100})->id == "b");
        CHECK(cs.nearestOpenable({117, 100}) == 0);                // b is open, so a is next
    }
    std::printf(fails ? "FAILED\n" : "all tests passed\n");
    return fails;
}
