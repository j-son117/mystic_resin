#pragma once

#include <SDL.h>
#include <string>
#include "TileMap.h"
#include "Player.h"
#include "Projectile.h"
#include "Chest.h"

// Game owns the SDL window/renderer and drives the main loop.
// Later systems (Map, Player, BattleSystem, EventScheduler, SaveManager)
// will be added as members here and updated/rendered from this class.
enum class Direction { Down = 0, Left = 1, Right = 2, Up = 3 };

class Game {
public:
    Game();
    ~Game();

    // Sets up SDL, window, renderer. Returns false on failure.
    bool init(const std::string& title, int width, int height);

    // Runs the main loop until the player quits. Blocks until exit.
    void run();

    // Tears down SDL resources.
    void shutdown();

private:
    void handleEvents();
    void updateCamera();
    void render();
    void renderChests();
    void onChestOpened(const Chest& chest);   // <- reward code goes here

    TileMap m_tileMap;
    SDL_Window*   m_window   = nullptr;
    SDL_Renderer* m_renderer = nullptr;
    bool          m_isRunning = false;

    SDL_Texture* m_playerTexture = nullptr;

    // Gameplay objects. Player and ProjectileSystem contain no SDL code at all.
    Player           m_player;
    ProjectileSystem m_projectiles;
    PlayerEvents     m_events;           // what the player did this tick (reused each tick)
    bool             m_mouseAim = false; // toggled with M
    bool             m_runTogglePending = false; // set by an event, consumed by the next tick
    SDL_GameController* m_controller = nullptr;  // first connected gamepad, if any

    ChestSystem m_chests;                 // chests on the map (passable; opened with E / gamepad Y)
    bool        m_interactPending = false; // set by an event, consumed by the next tick (like the run toggle)

    // Debug: remember the last melee swing so we can see it on screen for a moment.
    float m_meleeFlash = 0.0f;
    Vec2  m_meleeCenter;
    float m_meleeRadius = 0.0f;

    // Fixed-timestep simulation (see run()).
    static constexpr float kTick = 1.0f / 60.0f;
    float m_accumulator = 0.0f;

    InputState readInput() const;
    void tick(float dt);                 // one fixed step of game logic

    // camera stuff
    int m_windowWidth  = 0;
    int m_windowHeight = 0;
    int m_cameraX = 0;
    int m_cameraY = 0;


};
