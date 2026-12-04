#pragma once
#include <vector>
#include "core/Spawner.h"
#include "core/Progression.h"

// ---------------------------------------------------------------------------------------------
// CORE (reusable): the faction war, as maths. Nothing is drawn. While the player is away:
//   FRONTS      along a border between two zones, the besieging faction attacks the camps of the
//               zone it besieges. Camps NEAR the front send and receive squads most often.
//   SQUADS      an attack is a march: a squad leaves its camp, walks via the front to the defending
//               camp (taking real game-time), fights on arrival, and the survivors walk home. While
//               by default the whole camp marches and leaves nobody home (squadShare 1.0); reinforcements that spawn
//               while it is away can follow as a second squad. While
//               the player is away a squad is just a point moving along a route; the game can read
//               squads() to draw them, or kill them (squadKilled) when the player catches one.
// Kills feed each camp's swarm (an enemy kill counts like a player kill), winners earn XP so their
// veterans level up, and resting resets the whole war. A camp the player is near is skipped.
// ---------------------------------------------------------------------------------------------

struct WarTuning {                       // later loaded from data/spawns.json
    float skirmishSeconds   = 45.0f;     // how often each front gets a chance to fight
    float frontChance       = 0.8f;      // chance per interval that a front sees a battle (sieges are constant)
    float squadShare        = 1.0f;      // share of an attacking camp's home fighters that march out (1.0 = all, nobody stays)
    float defenderBonus     = 1.2f;      // defenders fight on home ground
    float loserCasualty     = 0.30f;     // share of the loser's fighters killed
    float winnerCasualty    = 0.10f;     // share of the winner's fighters killed
    float levelBias         = 10.0f;     // strength = fighters x (levelBias + veteran level)
    float warXpWeight       = 0.5f;      // war kills pay killXp(victim's veteran level) x this (the player's kills pay x1)
    int   levelOverZone     = 15;        // veterans may out-level their camp's band by this much...
    int   maxLevel          = 100;       // ...but never past this
    int   winsPerElite      = 2;         // every this many wins adds one veteran
    float frontFocusTiles   = 10.0f;     // camps this close to the front are picked far more often than distant ones
    float squadSpeedTiles   = 3.0f;      // marching speed, tiles per second
};

struct WarFront {                        // a border where one zone besieges another
    int  attackerZone = 0;               // the besieging zone (its faction attacks)
    int  defenderZone = 0;
    Vec2 pos;                            // a point on the border, world pixels
    bool hasPos = false;                 // false = every camp of the zone is equally likely
};

struct Skirmish {                        // one battle, for logs, tests and the HUD
    int attackerCamp = -1, defenderCamp = -1;
    int winner = -1, loser = -1;         // camp indexes
    int winnerLosses = 0, loserLosses = 0;
};
struct Launch  { int fromCamp = -1, toCamp = -1, fighters = 0; float travelSeconds = 0.0f; };
struct Arrival { int camp = -1, fighters = 0; };                    // a squad got home (or was turned back and got home)
struct WarEvents { std::vector<Skirmish> fights; std::vector<Launch> launched; std::vector<Arrival> returned; };

// How a squad walks between two points. The default is a straight line; the game can supply a route
// that follows the map (for example A* over the collision layer) and everything else stays the same.
class ISquadRoute {
public:
    virtual ~ISquadRoute() = default;
    virtual std::vector<Vec2> route(Vec2 from, Vec2 to) const { return {from, to}; }
};

struct Squad {                           // a group of one camp's fighters on the road
    int  fromCamp = -1, toCamp = -1;
    int  fighters = 0;
    bool returning = false;              // false: marching to the enemy camp, true: walking home
    Vec2 pos;                            // where it is right now, world pixels
    std::vector<Vec2> path;              // waypoints, in the direction it is walking now
    float travelled = 0.0f, length = 0.0f;
};

// A point on the shared border of two zone rectangles (x, y = top-left, w, h), world pixels.
Vec2 borderPoint(Vec2 aPos, Vec2 aSize, Vec2 bPos, Vec2 bSize);

class WarSim {
public:
    // One entry per camp, in the same order as the camps vector. Veterans start at the camp's average level.
    explicit WarSim(const std::vector<CampSpawner>& camps);

    void setFronts(std::vector<WarFront> fronts)       { m_fronts = std::move(fronts); }
    void setRoute(const ISquadRoute* route)            { m_route = route ? route : &m_straight; }

    // Call every tick. Returns what happened this tick (usually nothing).
    WarEvents step(float dt, std::vector<CampSpawner>& camps, Rng& rng, const SpawnTuning& spawn,
                   const WarTuning& war, const XpTuning& xp);

    // The player rested: back to the starting war. (Call CampSpawner::rest() on each camp too.)
    void reset(std::vector<CampSpawner>& camps);

    int  veteranLevel(int camp) const { return m_state.at(static_cast<size_t>(camp)).vet.level; }
    int  wins(int camp)         const { return m_state.at(static_cast<size_t>(camp)).wins; }

    const std::vector<Squad>& squads() const { return m_squads; }
    // The player killed `n` fighters of squad `index`. Each feeds the origin camp's swarm like any player kill.
    // A squad with nobody left disappears. (Indexes change when a squad disappears: look it up again.)
    void squadKilled(int index, int n, std::vector<CampSpawner>& camps, const SpawnTuning& spawn);

private:
    struct CampWar { Progress vet; int wins = 0; int baseLevel = 1; };
    int pickCamp(const std::vector<CampSpawner>& camps, int zone, const WarFront& f, Rng& rng,
                 const SpawnTuning& spawn, const WarTuning& war, int exclude, bool needHome) const;
    void launch(int ia, int id, const WarFront& f, const std::vector<CampSpawner>& camps, const WarTuning& war,
                const SpawnTuning& spawn, int fighters, WarEvents& ev);
    void fight(Squad& sq, std::vector<CampSpawner>& camps, Rng& rng, const SpawnTuning& spawn,
               const WarTuning& war, const XpTuning& xp, WarEvents& ev);
    void turnAround(Squad& sq) const;
    int  homeFighters(const CampSpawner& camp, int index) const;   // alive and not out on a march

    std::vector<CampWar>  m_state;
    std::vector<WarFront> m_fronts;
    std::vector<Squad>    m_squads;
    ISquadRoute           m_straight;
    const ISquadRoute*    m_route = &m_straight;
    float m_fightTimer = 0.0f;
};
