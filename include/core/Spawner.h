#pragma once
#include <string>
#include <vector>
#include "Vec2.h"
#include "core/Rng.h"

// ---------------------------------------------------------------------------------------------
// CORE (reusable): spawning. Decides WHEN, WHERE and AT WHAT LEVEL mobs appear. It never creates a
// mob itself: it returns SpawnRequests and the game turns each one into a Mob. No SDL, no game words.
//
//   CampSpawner     one per faction camp or guard post. The horde swarm lives here:
//                   every kill the player makes is answered by `swarmMultiplier` spawns at the camp's
//                   next spawn interval, up to a cap. Resting resets the swarm.
//   WorldSpawns     open-world spawns: mobs at FIXED map points. They are the "starting" population:
//                   filled when the game starts and again whenever the player rests or resets.
//                   A killed one stays dead until then.
// ---------------------------------------------------------------------------------------------

struct SpawnTuning {                 // later loaded from data/spawns.json
    float tileSize           = 32.0f;
    float intervalSeconds    = 20.0f;   // how often a camp spawns
    int   swarmMultiplier    = 2;       // spawns per kill the player makes
    float swarmCapMult       = 3.0f;    // fallback cap multiplier (used only if capMultFromZone is off)
    bool  capMultFromZone    = true;    // the cap multiplier IS the camp's zone number: zone 3 -> x3, zone 6 -> x6
    float activateTiles      = 45.0f;   // camps only run while the player is this close
    float minPlayerDistTiles = 12.0f;   // never spawn closer than this to the player (no pop-in)
    int   placementTries     = 12;      // attempts to find a legal spot per mob
};

struct SpawnRequest {
    int         campIndex  = -1;        // which camp asked (-1 if it came from a world spawn point)
    int         pointIndex = -1;        // which world spawn point asked (-1 if it came from a camp)
    std::string unit;                   // mob template id
    int         level = 1;
    Vec2        pos;                    // world pixels
    std::string faction;                // who it fights for (camps: the camp's faction; world spawns: usually "wildlife")
    bool        roam = false;           // wanders around its home instead of standing still
    float       leashPx = 0.0f;         // how far from `home` a roaming mob may wander
    Vec2        home;                   // where it belongs (its spawn spot)
};

// What the spawner needs to know about the map. Tests supply a fake one.
class ISpawnMap {
public:
    virtual ~ISpawnMap() = default;
    virtual bool walkable(Vec2 pos) const = 0;          // a mob can stand here
    virtual bool inNoSpawnZone(Vec2 pos) const = 0;     // allied camp safe area, town, and so on
};

struct CampDef {
    std::string id;
    std::string unit;
    std::string faction;
    int   zoneId   = 0;
    Vec2  pos;
    float radiusPx = 0.0f;              // mobs appear within this distance of pos
    int   minLevel = 1;
    int   maxLevel = 1;
    int   maxMobs  = 4;                 // the camp's normal population
    bool  fixedPost = false;            // guard post: spawns exactly at pos, ignores player distance
    float intervalSeconds  = -1.0f;     // -1 = use the tuning default
    int   swarmMultiplier  = -1;        // -1 = use the tuning default (guards use 1: no swarm)
    float swarmCapMult     = -1.0f;     // -1 = zone number (or the tuning fallback); guards set 1 explicitly
};

class CampSpawner {
public:
    explicit CampSpawner(CampDef def) : m_def(std::move(def)), m_alive(m_def.maxMobs) {}

    const CampDef& def() const   { return m_def; }

    // `alive` is the camp's whole population, REAL or VIRTUAL. While the player is away the mobs do not
    // exist on screen, but the camp still counts them (and the faction war can change the number).
    // When the player comes near, the missing ones are created. `real` is how many exist right now.
    int  alive() const           { return m_alive; }
    int  real() const            { return m_real; }
    bool awake() const           { return m_awake; }    // the player is close: no virtual war here
    int  pending() const         { return m_pending; }
    int  capacity(const SpawnTuning& t) const;          // the swarm cap, in mobs

    // The game calls these when one of this camp's REAL mobs dies.
    void onPlayerKill(const SpawnTuning& t);       // the player killed one: queues swarmMultiplier spawns
    void onLost();                                 // it died some other way: refilled one for one

    // The faction war killed `n` of this camp's (virtual) mobs. Each kill by an enemy feeds the swarm
    // exactly like a player kill. Does nothing to an awake camp.
    void warCasualties(int n, const SpawnTuning& t);

    // Veterans: this share of new spawns comes in at `level` instead of the camp's normal band.
    // Set by the faction war as a camp wins fights and its fighters level up.
    void setElites(int count, int level) { m_eliteCount = count; m_eliteLevel = level; }
    int  eliteCount() const { return m_eliteCount; }

    // Resting: everything resets. Returns how many REAL mobs the game must remove now. The camp goes
    // back to its normal population (created fresh when the player is near), with nothing owed and no veterans.
    int rest();

    // Call every tick. Returns the mobs to create right now (usually none).
    std::vector<SpawnRequest> update(float dt, Vec2 player, const SpawnTuning& t,
                                     const ISpawnMap& map, Rng& rng, int campIndex = -1);

private:
    float interval(const SpawnTuning& t) const { return m_def.intervalSeconds >= 0 ? m_def.intervalSeconds : t.intervalSeconds; }
    void  settleSwarm(const SpawnTuning& t);       // adds owed spawns to the virtual population, up to the cap

    CampDef m_def;
    int     m_alive;
    int     m_real        = 0;
    int     m_pending     = 0;       // spawns owed
    float   m_timer       = 0.0f;
    bool    m_awake       = false;
    int     m_eliteCount  = 0;
    int     m_eliteLevel  = 1;
};

// ---- open-world spawns: fixed points ----
struct WorldSpawnPoint {
    std::string id;
    std::string unit;                   // mob template id
    int   zoneId   = 0;
    Vec2  pos;                          // world pixels
    int   minLevel = 1;
    int   maxLevel = 1;
    std::string faction = "wildlife";  // open-world mobs are wildlife unless the map says otherwise
    bool  roam = false;                // false: stands at the point. true: wanders within leashPx of it
    float leashPx = 0.0f;
};

class WorldSpawns {
public:
    void setPoints(std::vector<WorldSpawnPoint> points);
    const std::vector<WorldSpawnPoint>& points() const { return m_points; }
    int  aliveCount() const;

    // Creates a mob at every EMPTY point (level rolled in the point's band). Points whose mob was killed
    // stay empty-handed until reset(). Call it at the start and again after reset().
    std::vector<SpawnRequest> populate(Rng& rng);

    // The game calls this when the mob from `pointIndex` dies. It stays dead until the next reset.
    void onKilled(int pointIndex);

    // Resting or resetting: returns the points whose mob is still alive (the game removes those mobs),
    // and marks every point empty so the next populate() brings back a fresh mob at each one.
    std::vector<int> reset();

private:
    std::vector<WorldSpawnPoint> m_points;
    enum class State { Empty, Alive, Killed };   // Empty = waiting to be filled; Killed = stays dead until reset
    std::vector<State>           m_state;
};
