#pragma once
#include <vector>
#include "Vec2.h"

// ---------------------------------------------------------------------------------------------
// CORE (reusable): how a mob notices the player. Pure logic: no SDL, no game words.
//   SIGHT   a cone in front of the mob, blocked by the map's sight layer. Instant.
//   HEARING a full circle around the mob, but the reaction is DELAYED: the mob only turns to face
//           the noise after `hearDelay` seconds, so a sneaky player can close in and strike first.
//   ALERT   a mob that spots the player warns nearby mobs of its group, and they warn theirs (a chain).
// ---------------------------------------------------------------------------------------------

// The numbers behind a mob's senses. They live in each mob template (data/mobs.json).
struct SenseParams {
    float sightTiles     = 8.0f;    // how far it can see, in tiles
    float fovDegrees     = 120.0f;  // width of the view cone (360 = sees all around)
    float hearTiles      = 3.0f;    // 360-degree hearing range, in tiles
    float hearDelay      = 1.0f;    // seconds of noise before it turns to look
    float giveUpSeconds  = 4.0f;    // after losing the player it searches this long, then goes home
    float alertTiles     = 6.0f;    // how far it warns other mobs when it spots the player
    float alertHopDelay  = 0.3f;    // seconds each step of the chain adds, so the warning ripples out
};

// The map's sight layer, seen through a tiny interface so tests can use a fake map.
class ISightMap {
public:
    virtual ~ISightMap() = default;
    virtual bool blocksSight(int tileX, int tileY) const = 0;
};

// True if nothing in the sight layer sits on the straight line between the two points (pixels).
bool hasLineOfSight(Vec2 from, Vec2 to, const ISightMap& map, float tileSize);

enum class AwareState {
    Idle,       // has not noticed the player
    Chasing,    // can see the player right now
    Searching   // lost sight or was warned: heads for the last known spot, gives up after a while
};

class Awareness {
public:
    explicit Awareness(Vec2 facing = {0.0f, 1.0f}) : m_facing(normalized(facing)) {}

    AwareState state()     const { return m_state; }
    Vec2       facing()    const { return m_facing; }
    Vec2       lastKnown() const { return m_lastKnown; }   // where the player was last seen or heard

    void setFacing(Vec2 dir) { Vec2 n = normalized(dir); if (length(n) > 0.0f) m_facing = n; }

    // Call once per tick. `hearScale` scales the hearing range: 1 = walking, more for running, less for sneaking.
    void update(float dt, Vec2 myPos, Vec2 playerPos, const SenseParams& p,
                const ISightMap& map, float tileSize, float hearScale = 1.0f);

    // Another mob warned us. After `delay` seconds an idle mob starts searching around `where`.
    void alertTo(Vec2 where, float delay = 0.0f);

    // True once, on the tick this mob first SPOTS the player with its eyes (not when merely warned).
    // The game uses it to start an alert chain, then the flag clears.
    bool takeSpottedEvent() { bool s = m_spotted; m_spotted = false; return s; }

private:
    AwareState m_state = AwareState::Idle;
    Vec2  m_facing;
    Vec2  m_lastKnown;
    float m_hearTimer  = 0.0f;
    float m_loseTimer  = 0.0f;
    bool  m_spotted    = false;
    bool  m_alertPending = false;
    float m_alertDelay = 0.0f;
    Vec2  m_alertWhere;
};

// ---- alert chain ----
struct AlertNode {
    Vec2  pos;
    float alertPx = 0.0f;     // this mob's warning range, in pixels
    int   group   = 0;        // only mobs of the same group warn each other (a camp or faction)
    bool  aware   = false;    // already alert: skipped, so nobody is warned twice
};
struct AlertResult { int index; int hops; };   // hops = how many steps from the mob that saw the player

// Starting from the mob at `source`, finds every mob that gets warned, directly or through others.
// Each mob warns the ones inside ITS OWN range, so the warning can chain across a whole camp.
// The source itself is not in the result. The result is in order, nearest hops first.
std::vector<AlertResult> propagateAlert(const std::vector<AlertNode>& mobs, int source);
