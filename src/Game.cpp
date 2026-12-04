#include "Game.h"
#include "ChestLoader.h"
#include <SDL_image.h>
#include <iostream>
#include <cmath>
#include <algorithm>

Game::Game() = default;
Game::~Game() { shutdown(); }

bool Game::init(const std::string& title, int width, int height) {
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER) != 0) {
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

    if (!m_tileMap.load(m_renderer, "assets/maps/main_world.tmj")) {
        std::cerr << "Failed to load main_world.tmj\n";
        return false;
    }

    // Chests live in the map's "chests" object layer. Missing chests are not fatal.
    if (!loadChests("assets/maps/main_world.tmj", m_chests)) std::cerr << "Warning: chests not loaded\n";
    std::cout << "Loaded " << m_chests.all().size() << " chests\n";

    // Start the player at the centre of the map. Position is the centre of the feet box, in pixels.
    m_player.setPosition({ m_tileMap.widthInTiles()  * 0.5f * TileMap::TILE_SIZE,
                           m_tileMap.heightInTiles() * 0.5f * TileMap::TILE_SIZE });

    // remember the window size
    m_windowWidth  = width;
    m_windowHeight = height;

    m_playerTexture = IMG_LoadTexture(m_renderer, "assets/sprites/player.png");
    if (!m_playerTexture) {
        std::cerr << "Failed to load player.png: " << IMG_GetError() << "\n";
        return false;
    }

    // Stops macOS printing "error messaging the mach port for IMKCFRunLoopWakeUpReliable".
    // We don't type text into the game, so we don't need SDL's text input.
    SDL_StopTextInput();

    // Use the first gamepad that is already plugged in.
    for (int i = 0; i < SDL_NumJoysticks(); ++i) {
        if (SDL_IsGameController(i)) { m_controller = SDL_GameControllerOpen(i); if (m_controller) break; }
    }

    m_isRunning = true;
    return true;
}

void Game::run() {
    Uint64 previousTicks = SDL_GetPerformanceCounter();
    const Uint64 frequency = SDL_GetPerformanceFrequency();

    while (m_isRunning) {
        Uint64 currentTicks = SDL_GetPerformanceCounter();
        float frameTime = static_cast<float>(currentTicks - previousTicks) / static_cast<float>(frequency);
        previousTicks = currentTicks;

        // After a hiccup (window drag, breakpoint) don't try to "catch up" for seconds of game time.
        frameTime = std::min(frameTime, 0.25f);

        handleEvents();

        // Fixed timestep: game logic always advances in identical 1/60 s slices, however fast
        // the screen refreshes. Same inputs -> same results on every machine (needed for
        // multiplayer later). Leftover time carries over to the next frame.
        m_accumulator += frameTime;
        while (m_accumulator >= kTick) {
            tick(kTick);
            m_accumulator -= kTick;
        }

        updateCamera();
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
        if (event.type == SDL_KEYDOWN && event.key.keysym.sym == SDLK_m && !event.key.repeat) {
            m_mouseAim = !m_mouseAim;   // switch between keyboard facing and mouse aiming
        }
        // Run toggle: Shift key, or B / Circle on a gamepad. Handled as an EVENT (one press = one
        // toggle). Reading "is it held" every tick would flip it 60 times a second.
        if (event.type == SDL_KEYDOWN && !event.key.repeat &&
            (event.key.keysym.sym == SDLK_LSHIFT || event.key.keysym.sym == SDLK_RSHIFT)) {
            m_runTogglePending = true;
        }
        if (event.type == SDL_CONTROLLERBUTTONDOWN && event.cbutton.button == SDL_CONTROLLER_BUTTON_B) {
            m_runTogglePending = true;
        }
        // Interact / open: E or Enter, or Y / Triangle on a gamepad. One press = one try.
        if (event.type == SDL_KEYDOWN && !event.key.repeat &&
            (event.key.keysym.sym == SDLK_e || event.key.keysym.sym == SDLK_RETURN)) {
            m_interactPending = true;
        }
        if (event.type == SDL_CONTROLLERBUTTONDOWN && event.cbutton.button == SDL_CONTROLLER_BUTTON_Y) {
            m_interactPending = true;
        }
        if (event.type == SDL_CONTROLLERDEVICEADDED && !m_controller) {
            m_controller = SDL_GameControllerOpen(event.cdevice.which);
        }
        if (event.type == SDL_CONTROLLERDEVICEREMOVED && m_controller &&
            event.cdevice.which == SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(m_controller))) {
            SDL_GameControllerClose(m_controller);
            m_controller = nullptr;
        }
    }
}

InputState Game::readInput() const {
    const Uint8* keys = SDL_GetKeyboardState(nullptr);
    InputState in;

    // Opposite keys cancel out; diagonals appear when one horizontal and one vertical key are held.
    in.moveX = (keys[SDL_SCANCODE_RIGHT] || keys[SDL_SCANCODE_D] ? 1 : 0)
             - (keys[SDL_SCANCODE_LEFT]  || keys[SDL_SCANCODE_A] ? 1 : 0);
    in.moveY = (keys[SDL_SCANCODE_DOWN]  || keys[SDL_SCANCODE_S] ? 1 : 0)
             - (keys[SDL_SCANCODE_UP]    || keys[SDL_SCANCODE_W] ? 1 : 0);

    int mouseX = 0, mouseY = 0;
    const Uint32 buttons = SDL_GetMouseState(&mouseX, &mouseY);

    in.melee      = keys[SDL_SCANCODE_Z] || keys[SDL_SCANCODE_J];
    in.ranged     = keys[SDL_SCANCODE_X] || keys[SDL_SCANCODE_K] || (buttons & SDL_BUTTON(SDL_BUTTON_LEFT));
    in.holdFacing = keys[SDL_SCANCODE_LCTRL] || keys[SDL_SCANCODE_RCTRL];   // (Shift is now the run toggle)
    in.mouseAim   = m_mouseAim;

    // --- Gamepad: d-pad or left stick moves, X / Square = melee, A / Cross = ranged,
    //     right shoulder = hold facing. (B / Circle toggles running, see handleEvents.) ---
    if (m_controller) {
        auto btn = [&](SDL_GameControllerButton b) { return SDL_GameControllerGetButton(m_controller, b) != 0; };
        constexpr int kDead = 12000;   // stick values run -32768..32767; ignore small drift
        const int sx = SDL_GameControllerGetAxis(m_controller, SDL_CONTROLLER_AXIS_LEFTX);
        const int sy = SDL_GameControllerGetAxis(m_controller, SDL_CONTROLLER_AXIS_LEFTY);

        if (btn(SDL_CONTROLLER_BUTTON_DPAD_RIGHT) || sx >  kDead) in.moveX =  1;
        if (btn(SDL_CONTROLLER_BUTTON_DPAD_LEFT)  || sx < -kDead) in.moveX = -1;
        if (btn(SDL_CONTROLLER_BUTTON_DPAD_DOWN)  || sy >  kDead) in.moveY =  1;
        if (btn(SDL_CONTROLLER_BUTTON_DPAD_UP)    || sy < -kDead) in.moveY = -1;

        in.melee      = in.melee  || btn(SDL_CONTROLLER_BUTTON_X);
        in.ranged     = in.ranged || btn(SDL_CONTROLLER_BUTTON_A);
        in.holdFacing = in.holdFacing || btn(SDL_CONTROLLER_BUTTON_RIGHTSHOULDER);
    }

    // Mouse position is in window pixels; add the camera to get world pixels.
    in.mouseWorld = { static_cast<float>(mouseX + m_cameraX), static_cast<float>(mouseY + m_cameraY) };
    return in;
}

void Game::tick(float dt) {
    InputState in = readInput();
    in.toggleRun = m_runTogglePending;   // true for this one tick only
    m_runTogglePending = false;

    m_events.clear();
    m_player.update(dt, in, m_tileMap, m_events);

    // Turn what the player did into world objects.
    for (const ProjectileSpawn& s : m_events.projectiles) m_projectiles.spawn(s);
    for (const MeleeHit& h : m_events.melee) {
        // Later: test this circle against enemies and hurt them. For now just show it.
        m_meleeCenter = h.center;  m_meleeRadius = h.radius;  m_meleeFlash = 0.12f;
    }
    m_meleeFlash = std::max(0.0f, m_meleeFlash - dt);

    m_projectiles.update(dt, m_tileMap);

    // Open a chest: only when we are not in the middle of an attack.
    if (m_interactPending && m_player.phase() == ActionPhase::None) {
        if (const Chest* opened = m_chests.tryOpenNear(m_player.position())) onChestOpened(*opened);
    }
    m_interactPending = false;
}

void Game::onChestOpened(const Chest& chest) {
    // The chest has already switched to its "open" sprite and can never open again.
    // TODO (reward code): roll chest.lootTable and give the player the result.
    std::cout << "Opened " << chest.id << " (loot table: " << chest.lootTable << ", zone " << chest.zoneId << ")\n";
}

void Game::renderChests() {
    const int screenW = m_windowWidth, screenH = m_windowHeight;
    const int openable = m_chests.nearestOpenable(m_player.position());   // chest to hint, or -1
    int index = 0;
    for (const Chest& c : m_chests.all()) {
        const int wx = static_cast<int>(c.pos.x) - TileMap::TILE_SIZE / 2;
        const int wy = static_cast<int>(c.pos.y) - TileMap::TILE_SIZE / 2;
        if (wx + TileMap::TILE_SIZE < m_cameraX || wy + TileMap::TILE_SIZE < m_cameraY ||
            wx > m_cameraX + screenW || wy > m_cameraY + screenH) { ++index; continue; }   // off screen

        m_tileMap.drawTile(m_renderer, c.tile(), wx, wy, m_cameraX, m_cameraY);

        if (index == openable) {   // little bobbing marker: "you can open this"
            const int bob = static_cast<int>(std::lround(std::sin(SDL_GetTicks() / 150.0) * 2.0));
            SDL_Rect arrow { wx + TileMap::TILE_SIZE / 2 - 4 - m_cameraX, wy - 10 + bob - m_cameraY, 8, 8 };
            SDL_SetRenderDrawColor(m_renderer, 255, 255, 255, 255);
            SDL_RenderFillRect(m_renderer, &arrow);
            SDL_SetRenderDrawColor(m_renderer, 20, 20, 20, 255);
            SDL_RenderDrawRect(m_renderer, &arrow);
        }
        ++index;
    }
}

void Game::updateCamera() {
    // Centre on the player (rounded to whole pixels so tiles don't shimmer), then clamp to the map.
    const Vec2 p = m_player.position();
    m_cameraX = static_cast<int>(std::lround(p.x)) - m_windowWidth  / 2;
    m_cameraY = static_cast<int>(std::lround(p.y)) - m_windowHeight / 2;

    int maxCameraX = m_tileMap.widthInTiles()  * TileMap::TILE_SIZE - m_windowWidth;
    int maxCameraY = m_tileMap.heightInTiles() * TileMap::TILE_SIZE - m_windowHeight;

    if (maxCameraX < 0) m_cameraX = maxCameraX / 2;
    else                m_cameraX = std::clamp(m_cameraX, 0, maxCameraX);

    if (maxCameraY < 0) m_cameraY = maxCameraY / 2;
    else                m_cameraY = std::clamp(m_cameraY, 0, maxCameraY);
}

void Game::render() {
    SDL_RenderClear(m_renderer);
    m_tileMap.render(m_renderer, m_cameraX, m_cameraY);
    renderChests();   // chests are drawn under the player, so you can walk over them

    // --- Player sprite ---
    // The sheet only has 4 facing rows, so a diagonal aim uses the nearest one.
    const Vec2 aim = m_player.aimDir();
    int row;
    if (std::fabs(aim.x) > std::fabs(aim.y)) row = aim.x < 0 ? 1 : 2;   // Left : Right
    else                                      row = aim.y < 0 ? 3 : 0;   // Up : Down
    (void)Direction::Down; // rows: Down=0 Left=1 Right=2 Up=3 (see Direction in this header)

    // Walk animation is driven by distance walked: swap foot every 12 px (so running animates faster on its own).
    int frame = 0;
    if (m_player.isMoving()) frame = (static_cast<int>(m_player.walkDistance() / 12.0f) % 2 == 0) ? 1 : 2;

    SDL_Rect spriteSource { frame * TileMap::TILE_SIZE, row * TileMap::TILE_SIZE,
                            TileMap::TILE_SIZE, TileMap::TILE_SIZE };

    // The position is the centre of the FEET box, so the 32x32 sprite is drawn so that its
    // bottom sits just under that point.
    const Vec2 p = m_player.position();
    SDL_Rect playerOnScreen {
        static_cast<int>(std::lround(p.x)) - TileMap::TILE_SIZE / 2 - m_cameraX,
        static_cast<int>(std::lround(p.y)) - (TileMap::TILE_SIZE - 8) - m_cameraY,
        TileMap::TILE_SIZE, TileMap::TILE_SIZE
    };
    SDL_RenderCopy(m_renderer, m_playerTexture, &spriteSource, &playerOnScreen);

    // --- Projectiles (placeholder: small yellow squares) ---
    SDL_SetRenderDrawColor(m_renderer, 255, 220, 40, 255);
    for (const Projectile& pr : m_projectiles.all()) {
        SDL_Rect r { static_cast<int>(pr.pos.x - pr.radius) - m_cameraX,
                     static_cast<int>(pr.pos.y - pr.radius) - m_cameraY,
                     static_cast<int>(pr.radius * 2), static_cast<int>(pr.radius * 2) };
        SDL_RenderFillRect(m_renderer, &r);
    }

    // --- Melee swing (placeholder: outlined box for a few frames) ---
    if (m_meleeFlash > 0.0f) {
        SDL_SetRenderDrawColor(m_renderer, 255, 255, 255, 255);
        SDL_Rect r { static_cast<int>(m_meleeCenter.x - m_meleeRadius) - m_cameraX,
                     static_cast<int>(m_meleeCenter.y - m_meleeRadius) - m_cameraY,
                     static_cast<int>(m_meleeRadius * 2), static_cast<int>(m_meleeRadius * 2) };
        SDL_RenderDrawRect(m_renderer, &r);
    }

    SDL_SetRenderDrawColor(m_renderer, 0, 0, 0, 255);   // clear colour for next frame
    SDL_RenderPresent(m_renderer);
}

void Game::shutdown() {
    if (m_controller) { SDL_GameControllerClose(m_controller); m_controller = nullptr; }
    if (m_playerTexture) { SDL_DestroyTexture(m_playerTexture); m_playerTexture = nullptr; }
    if (m_renderer) { SDL_DestroyRenderer(m_renderer); m_renderer = nullptr; }
    if (m_window)   { SDL_DestroyWindow(m_window);     m_window = nullptr; }
    IMG_Quit();
    SDL_Quit();
}
