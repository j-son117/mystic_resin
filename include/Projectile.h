#pragma once
#include <vector>
#include "Vec2.h"
#include "World.h"

// A request to create a projectile. Whoever attacks (player, later mobs)
// produces one of these; the ProjectileSystem turns it into a live projectile.
struct ProjectileSpawn {
    Vec2  pos;        // where it starts
    Vec2  vel;        // pixels per second, any angle
    float radius;     // size, for hitting things later
    float maxRange;   // pixels it can fly before it fades
    float damage;
};

struct Projectile {
    Vec2  pos;
    Vec2  vel;
    float radius   = 4.0f;
    float maxRange = 300.0f;
    float damage   = 0.0f;
    float traveled = 0.0f;
    bool  alive    = true;
};

class ProjectileSystem {
public:
    void spawn(const ProjectileSpawn& s);
    void update(float dt, const IWorld& world);
    const std::vector<Projectile>& all() const { return m_projectiles; }

private:
    std::vector<Projectile> m_projectiles;
};
