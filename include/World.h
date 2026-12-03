#pragma once

constexpr float kTileSize = 32.0f;

// What the player and projectiles need to know about the map.
// TileMap implements this. Tests implement a tiny fake one, so movement and
// projectile code can be checked without SDL or a real map.
class IWorld {
public:
    virtual ~IWorld() = default;

    // Does a box centred on (cx, cy) with half-width hw and half-height hh
    // overlap anything that blocks WALKING? (The `collision` layer.)
    virtual bool boxBlocksMovement(float cx, float cy, float hw, float hh) const = 0;

    // Does this point stop a PROJECTILE? (The `sight` layer. Water blocks
    // walking but not arrows, so it is on `collision` only.)
    virtual bool pointBlocksProjectile(float x, float y) const = 0;
};
