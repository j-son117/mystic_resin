#include "Player.h"
#include <algorithm>
#include <cmath>

namespace {
constexpr float kEps     = 0.01f;  // gap left between the player and a wall
constexpr float kMaxStep = 8.0f;   // never move more than this in one collision check

// Move along ONE axis. If the new spot is inside a wall, put the box flush against
// the edge of the tile we hit instead (so there is no visible gap at the wall).
void moveAxis(Vec2& pos, float delta, bool horizontal, float hw, float hh, const IWorld& world) {
    if (delta == 0.0f) return;

    float newX = pos.x + (horizontal ? delta : 0.0f);
    float newY = pos.y + (horizontal ? 0.0f : delta);

    if (!world.boxBlocksMovement(newX, newY, hw, hh)) {
        pos.x = newX;
        pos.y = newY;
        return;
    }

    if (horizontal) {
        if (delta > 0.0f) pos.x = std::floor((newX + hw) / kTileSize) * kTileSize - hw - kEps;       // wall on the right
        else              pos.x = (std::floor((newX - hw) / kTileSize) + 1.0f) * kTileSize + hw + kEps; // wall on the left
    } else {
        if (delta > 0.0f) pos.y = std::floor((newY + hh) / kTileSize) * kTileSize - hh - kEps;       // wall below
        else              pos.y = (std::floor((newY - hh) / kTileSize) + 1.0f) * kTileSize + hh + kEps; // wall above
    }
}
} // namespace

void moveAndSlide(Vec2& pos, Vec2 delta, float hw, float hh, const IWorld& world) {
    // Several small steps, each one X then Y. Moving the axes separately is what makes
    // you SLIDE along a wall instead of sticking to it when you push diagonally into it.
    float biggest = std::max(std::fabs(delta.x), std::fabs(delta.y));
    int   steps   = std::max(1, static_cast<int>(std::ceil(biggest / kMaxStep)));
    Vec2  step { delta.x / steps, delta.y / steps };

    for (int i = 0; i < steps; ++i) {
        moveAxis(pos, step.x, true,  hw, hh, world);
        moveAxis(pos, step.y, false, hw, hh, world);
    }
}

bool Player::meleeHitCircle(Vec2& center, float& radius) const {
    if (m_action.phase != ActionPhase::Active || m_action.ability->kind != AbilityKind::Melee) return false;
    center = m_pos + m_aim * m_action.ability->reach;
    radius = m_action.ability->hitRadius;
    return true;
}

void Player::startAction(const Ability& a) {
    m_action.ability = &a;
    m_action.phase   = ActionPhase::Windup;
    m_action.timer   = 0.0f;
}

void Player::fire(PlayerEvents& out) {
    const Ability& a = *m_action.ability;
    if (a.kind == AbilityKind::Melee) {
        out.melee.push_back({ m_pos + m_aim * a.reach, a.hitRadius, a.damage });
    } else {
        out.projectiles.push_back({ m_pos + m_aim * a.spawnOffset, m_aim * a.projSpeed,
                                    a.projRadius, a.projRange, a.damage });
    }
}

void Player::advanceAction(float dt, PlayerEvents& out) {
    if (m_action.phase == ActionPhase::None) return;

    m_action.timer += dt;

    // A loop (not a single `if`) so a long frame can carry us through several phases.
    while (m_action.phase != ActionPhase::None) {
        const Ability& a = *m_action.ability;
        if (m_action.phase == ActionPhase::Windup) {
            if (m_action.timer < a.windup) break;
            m_action.timer -= a.windup;
            m_action.phase = ActionPhase::Active;
            fire(out);                       // the hit / shot happens right as Active begins
        } else if (m_action.phase == ActionPhase::Active) {
            if (m_action.timer < a.active) break;
            m_action.timer -= a.active;
            m_action.phase = ActionPhase::Recovery;
        } else { // Recovery
            if (m_action.timer < a.recovery) break;
            m_action = Action{};             // back to None: free to move and act again
        }
    }
}

void Player::update(float dt, const InputState& in, const IWorld& world, PlayerEvents& out) {
    const bool wantsToMove = (in.moveX != 0 || in.moveY != 0);
    // Normalising makes a diagonal exactly as fast as a straight line (1, 1) would otherwise be 41% faster.
    const Vec2 wish = normalized({ static_cast<float>(in.moveX), static_cast<float>(in.moveY) });

    // 1. Aim / facing. Locked while an action is running, so a swing can't be steered mid-way.
    if (m_action.phase == ActionPhase::None) {
        if (in.mouseAim) {
            Vec2 toCursor = in.mouseWorld - m_pos;
            if (length(toCursor) > 4.0f) m_aim = normalized(toCursor);
        } else if (wantsToMove && !in.holdFacing) {
            m_aim = wish;                     // 8 directions fall out of the arrow/WASD combos
        }
    }

    // 2. Run toggle. Only changes while free, so you can't start running mid-swing.
    if (m_action.phase == ActionPhase::None && in.toggleRun) m_running = !m_running;

    // 3. Start an action if we are free and one is requested (aim is already up to date).
    //    Attacking cancels running. Being hit does NOT (nothing here touches m_running for that).
    if (m_action.phase == ActionPhase::None) {
        if      (in.melee)  { startAction(Abilities::Slash); m_running = false; }
        else if (in.ranged) { startAction(Abilities::Shot);  m_running = false; }
    }

    // 4. Advance the current action (may fire an attack).
    advanceAction(dt, out);

    // 5. Move. An action can slow us (or root us); otherwise walk, or run if run mode is on.
    const float mult = (m_action.phase == ActionPhase::None) ? (m_running ? kRunMult : 1.0f)
                                                              : m_action.ability->moveMult;
    const Vec2 before = m_pos;
    moveAndSlide(m_pos, wish * (kWalkSpeed * mult * dt), kHalfW, kHalfH, world);

    const float moved = length(m_pos - before);
    m_walkDistance += moved;
    m_isMoving = wantsToMove && moved > 0.01f;   // pushing against a wall is not "walking"
}
