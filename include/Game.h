#pragma once

#include <SDL.h>
#include <string>

// Game owns the SDL window/renderer and drives the main loop.
// Later systems (Map, Player, BattleSystem, EventScheduler, SaveManager)
// will be added as members here and updated/rendered from this class.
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
    void update(float deltaTime);
    void render();

    SDL_Window*   m_window   = nullptr;
    SDL_Renderer* m_renderer = nullptr;
    bool          m_isRunning = false;

    // Simple placeholder "player" square until the tile/sprite system exists.
    SDL_Rect m_playerRect { 100, 100, 32, 32 };
    float    m_moveSpeed = 200.0f; // pixels per second
};
