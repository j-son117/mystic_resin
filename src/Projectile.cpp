#include "Projectile.h"
#include <algorithm>
#include <cmath>

void ProjectileSystem::spawn(const ProjectileSpawn& s) {
    Projectile p;
    p.pos = s.pos;  p.vel = s.vel;  p.radius = s.radius;
    p.maxRange = s.maxRange;  p.damage = s.damage;
    m_projectiles.push_back(p);
}

void ProjectileSystem::update(float dt, const IWorld& world) {
    constexpr float kMaxStep = 6.0f;   // never move more than this between wall checks

    for (Projectile& p : m_projectiles) {
        // A fast projectile can cover more than a whole tile in one update. If we only
        // checked the end point it could jump straight over a thin wall ("tunnelling").
        // So we move in small steps and check for walls after each one.
        Vec2  move = p.vel * dt;
        float dist = length(move);
        int   steps = std::max(1, static_cast<int>(std::ceil(dist / kMaxStep)));
        Vec2  stepMove = move * (1.0f / steps);
        float stepDist = dist / steps;

        for (int i = 0; i < steps; ++i) {
            p.pos = p.pos + stepMove;
            p.traveled += stepDist;

            if (world.pointBlocksProjectile(p.pos.x, p.pos.y) || p.traveled >= p.maxRange) {
                p.alive = false;
                break;
            }
        }
    }

    // Remove the ones that hit something or ran out of range.
    m_projectiles.erase(
        std::remove_if(m_projectiles.begin(), m_projectiles.end(),
                       [](const Projectile& p) { return !p.alive; }),
        m_projectiles.end());
}
