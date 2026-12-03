#pragma once
#include <vector>
#include "Abilities.h"
#include "Projectile.h"
#include "Vec2.h"
#include "World.h"

// What the player is asking for this frame. Game turns keyboard/mouse into this.
// Because Player only sees an InputState (never SDL), it can be tested on its
// own, and later a network server could feed it inputs from remote players.
struct InputState {
    int  moveX = 0;           // -1, 0, +1
    int  moveY = 0;
    bool melee = false;
    bool ranged = false;
    bool toggleRun = false;   // true for ONE tick when the run key/button was just pressed
    bool holdFacing = false;  // keyboard aim: keep facing the same way while moving
    bool mouseAim = false;    // aim at the cursor instead of the facing direction
    Vec2 mouseWorld;          // cursor position in world pixels
};

// What happened this update that the rest of the game must react to.
struct MeleeHit { Vec2 center; float radius; float damage; };
struct PlayerEvents {
    std::vector<MeleeHit>         melee;
    std::vector<ProjectileSpawn>  projectiles;
    void clear() { melee.clear(); projectiles.clear(); }
};

enum class ActionPhase { None, Windup, Active, Recovery };

// Move a box by `delta`, stopping at walls and sliding along them.
// `pos` is the centre of the box; hw/hh are its half-width/half-height.
void moveAndSlide(Vec2& pos, Vec2 delta, float hw, float hh, const IWorld& world);

class Player {
public:
    // The collision box is smaller than the 32x32 sprite and sits at the feet.
    static constexpr float kHalfW = 9.0f;      // box is 18 px wide
    static constexpr float kHalfH = 6.0f;      // and 12 px tall
    static constexpr float kWalkSpeed = 150.0f; // pixels per second
    static constexpr float kRunMult   = 1.7f;   // running speed = walk speed x this

    void setPosition(Vec2 p) { m_pos = p; }
    Vec2 position() const { return m_pos; }
    Vec2 aimDir() const { return m_aim; }              // unit vector
    bool isMoving() const { return m_isMoving; }
    bool isRunning() const { return m_running; }
    float walkDistance() const { return m_walkDistance; } // drives the walk animation
    ActionPhase phase() const { return m_action.phase; }

    // True (and fills centre/radius) while a melee swing's hit is "live".
    bool meleeHitCircle(Vec2& center, float& radius) const;

    void update(float dt, const InputState& in, const IWorld& world, PlayerEvents& out);

private:
    struct Action {
        const Ability* ability = nullptr;
        ActionPhase    phase = ActionPhase::None;
        float          timer = 0.0f;   // seconds spent in the current phase
    };

    void startAction(const Ability& a);
    void advanceAction(float dt, PlayerEvents& out);
    void fire(PlayerEvents& out);

    Vec2   m_pos;                    // centre of the collision box, world pixels
    Vec2   m_aim { 0.0f, 1.0f };     // which way we face/aim (starts facing down)
    Action m_action;
    bool   m_isMoving = false;
    bool   m_running = false;       // run mode is ON (a toggle, not "held")
    float  m_walkDistance = 0.0f;
};
