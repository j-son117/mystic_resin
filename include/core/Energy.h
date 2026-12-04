#pragma once

// ---------------------------------------------------------------------------------------------
// CORE (reusable): the shared energy meter ("stamina"). Players spend it on shots and spells;
// ranged mobs spend it too, so they cannot fire forever. No SDL, no game words.
// ---------------------------------------------------------------------------------------------
class EnergyMeter {
public:
    EnergyMeter() = default;
    EnergyMeter(float maxEnergy, float regenPerSecond, float regenDelay = 0.5f)
        : m_max(maxEnergy), m_cur(maxEnergy), m_regen(regenPerSecond), m_delay(regenDelay) {}

    float current() const { return m_cur; }
    float max()     const { return m_max; }
    bool  has(float cost) const { return m_cur >= cost; }

    // Spends `cost` if there is enough, and returns true. Otherwise changes nothing and returns false.
    // Spending also pauses the refill for the regen delay (half a second by default).
    bool trySpend(float cost);

    // Call once per tick with the time step in seconds. Refills the meter after the pause.
    void update(float dt);

    void refill() { m_cur = m_max; m_pause = 0.0f; }

private:
    float m_max   = 0.0f;
    float m_cur   = 0.0f;
    float m_regen = 0.0f;
    float m_delay = 0.5f;
    float m_pause = 0.0f;   // seconds left before refilling starts again
};
