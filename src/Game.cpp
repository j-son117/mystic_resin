#include "Game.h"
#include <SDL_image.h>
#include <iostream>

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
    // Placeholder free-form movement so you can confirm input + rendering
    // work end to end. This will be replaced by grid-locked tile movement
    // once the Map/TileGrid system exists.
    const Uint8* keys = SDL_GetKeyboardState(nullptr);
    float distance = m_moveSpeed * deltaTime;

    if (keys[SDL_SCANCODE_UP])    m_playerRect.y -= static_cast<int>(distance);
    if (keys[SDL_SCANCODE_DOWN])  m_playerRect.y += static_cast<int>(distance);
    if (keys[SDL_SCANCODE_LEFT])  m_playerRect.x -= static_cast<int>(distance);
    if (keys[SDL_SCANCODE_RIGHT]) m_playerRect.x += static_cast<int>(distance);
}

void Game::render() {
    SDL_SetRenderDrawColor(m_renderer, 34, 139, 34, 255); // grass green background
    SDL_RenderClear(m_renderer);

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
