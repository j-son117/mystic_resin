#pragma once

#include <SDL.h>
#include <string>
#include "TileMap.h"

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

    TileMap m_tileMap;
    SDL_Window*   m_window   = nullptr;
    SDL_Renderer* m_renderer = nullptr;
    bool          m_isRunning = false;

    SDL_Rect m_playerRect { 0, 0, TileMap::TILE_SIZE, TileMap::TILE_SIZE };

    // Logical position, in TILES. Collision uses this.
    int m_tileX = 1;
    int m_tileY = 1;

    // Movement state
    bool  m_isMoving = false;
    int   m_targetTileX = 1;
    int   m_targetTileY = 1;

    // Visual position, in PIXELS. Slides toward the target tile during a step.
    float m_pixelX = 1.0f * TileMap::TILE_SIZE;
    float m_pixelY = 1.0f * TileMap::TILE_SIZE;

    float m_moveSpeed = 128.0f; // pixels per second (4 tiles/sec at 32px tiles)
};
