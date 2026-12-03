#pragma once

enum class AbilityKind { Melee, Projectile };

// Everything that makes an attack feel different lives in this one table row.
// Later we can load these from a JSON file so each class (knight, wizard,
// archer) gets its own set without touching the code.
struct Ability {
    AbilityKind kind;

    // Timeline, in seconds: wind-up -> active -> recovery.
    float windup;     // getting ready; the hit has not happened yet
    float active;     // the hit/shot happens at the START of this phase
    float recovery;   // cool-down before you can act again

    // 1.0 = walk at full speed while doing it, 0.0 = rooted in place.
    float moveMult;

    float damage;

    // Melee: a circle `reach` pixels in front of the player, `hitRadius` wide.
    float reach;
    float hitRadius;

    // Projectile: how it flies.
    float projSpeed;     // pixels per second
    float projRange;     // pixels
    float projRadius;
    float spawnOffset;   // how far in front of the player it appears
};

namespace Abilities {
    //                                kind                   windup active recovery moveMult dmg reach hitR  speed range rad  offs
    inline constexpr Ability Slash = { AbilityKind::Melee,      0.10f, 0.12f, 0.18f, 0.30f, 10, 24.0f, 20.0f, 0,    0,   0,    0 };
    inline constexpr Ability Shot  = { AbilityKind::Projectile, 0.12f, 0.02f, 0.22f, 0.50f,  6, 0,     0,    360.0f, 320.0f, 4.0f, 14.0f };
}
