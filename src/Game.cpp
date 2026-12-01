#include "Game.h"
#include <SDL_image.h>
#include <iostream>
#include <cmath>

Game::Game() = default;
Game::~Game() { shutdown(); }

bool Game::init(const std::string& title, int width, int height) {
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO) != 0) {
        std::cerr << "SDL_Init failed: " << SDL_GetError() << "\n";
        return false;
    }

    if (!(IMG_Init(IMG_INIT_PNG) & IMG_INIT_PNG)) {
        std::cerr << "IMG_Init failed: " << IMG_GetError() << "\n";
        return false;
    }

    m_window = SDL_CreateWindow(
        title.c_str(),
        SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
        width, height,
        SDL_WINDOW_SHOWN
    );
    if (!m_window) {
        std::cerr << "SDL_CreateWindow failed: " << SDL_GetError() << "\n";
        return false;
    }

    m_renderer = SDL_CreateRenderer(
        m_window, -1,
        SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC
    );

    if (!m_renderer) {
        std::cerr << "SDL_CreateRenderer failed: " << SDL_GetError() << "\n";
        return false;
    }

    if (!m_tileMap.load(m_renderer, "assets/maps/test_map.tmj")) {
        std::cerr << "Failed to load test_map.tmj\n";
        return false;
    }

    m_isRunning = true;
    return true;
}

void Game::run() {
    Uint64 previousTicks = SDL_GetPerformanceCounter();
    const Uint64 frequency = SDL_GetPerformanceFrequency();

    while (m_isRunning) {
        Uint64 currentTicks = SDL_GetPerformanceCounter();
        float deltaTime = static_cast<float>(currentTicks - previousTicks) / static_cast<float>(frequency);
        previousTicks = currentTicks;

        handleEvents();
        update(deltaTime);
        render();
    }
}

void Game::handleEvents() {
    SDL_Event event;
    while (SDL_PollEvent(&event)) {
        if (event.type == SDL_QUIT) {
            m_isRunning = false;
        }
        if (event.type == SDL_KEYDOWN && event.key.keysym.sym == SDLK_ESCAPE) {
            m_isRunning = false;
        }
    }
}

void Game::update(float deltaTime) {
    // --- Phase 1: if standing still, see whether the player wants to step ---
    if (!m_isMoving) {
        const Uint8* keys = SDL_GetKeyboardState(nullptr);

        int dx = 0;
        int dy = 0;
        if      (keys[SDL_SCANCODE_UP])    dy = -1;
        else if (keys[SDL_SCANCODE_DOWN])  dy =  1;
        else if (keys[SDL_SCANCODE_LEFT])  dx = -1;
        else if (keys[SDL_SCANCODE_RIGHT]) dx =  1;

        if (dx != 0 || dy != 0) {
            int nextX = m_tileX + dx;
            int nextY = m_tileY + dy;

            if (m_tileMap.isWalkable(nextX, nextY)) {
                m_targetTileX = nextX;
                m_targetTileY = nextY;
                m_isMoving = true;
            }
        }
    }

    // --- Phase 2: if mid-step, slide toward the target tile ---
    if (m_isMoving) {
        float targetPixelX = static_cast<float>(m_targetTileX * TileMap::TILE_SIZE);
        float targetPixelY = static_cast<float>(m_targetTileY * TileMap::TILE_SIZE);

        float remainingX = targetPixelX - m_pixelX;
        float remainingY = targetPixelY - m_pixelY;
        float distance   = std::abs(remainingX) + std::abs(remainingY);
        float step       = m_moveSpeed * deltaTime;

        if (distance <= step) {
            // Close enough: snap exactly onto the tile and finish the step.
            m_pixelX = targetPixelX;
            m_pixelY = targetPixelY;
            m_tileX  = m_targetTileX;
            m_tileY  = m_targetTileY;
            m_isMoving = false;
        } else {
            m_pixelX += (remainingX / distance) * step;
            m_pixelY += (remainingY / distance) * step;
        }
    }

    // --- Copy the float pixel position into the rect we draw ---
    m_playerRect.x = static_cast<int>(m_pixelX);
    m_playerRect.y = static_cast<int>(m_pixelY);
}

void Game::render() {
    SDL_SetRenderDrawColor(m_renderer, 34, 139, 34, 255); // grass green background
    SDL_RenderClear(m_renderer);

    m_tileMap.render(m_renderer, 0, 0);

    SDL_SetRenderDrawColor(m_renderer, 220, 20, 60, 255); // placeholder player color
    SDL_RenderFillRect(m_renderer, &m_playerRect);

    SDL_RenderPresent(m_renderer);
}

void Game::shutdown() {
    if (m_renderer) { SDL_DestroyRenderer(m_renderer); m_renderer = nullptr; }
    if (m_window)   { SDL_DestroyWindow(m_window);     m_window = nullptr; }
    IMG_Quit();
    SDL_Quit();
}
