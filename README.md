# RPG Project

A from-scratch, SDL2 + C++ starter skeleton for a tile-based RPG (Pokémon
Gold/Silver-inspired). This is intentionally minimal right now: it opens a
window, runs a game loop, and draws a movable placeholder square. Every
future system (tilemap, battles, day/time events, save/load, networking)
gets built on top of this.

## Project layout

```
rpg-project/
├── CMakeLists.txt      # Build configuration (all platforms)
├── src/                # All .cpp source files (auto-globbed by CMake)
│   ├── main.cpp        # Entry point
│   └── Game.cpp         # Main loop, SDL setup, input/update/render
├── include/             # All .h header files
│   └── Game.h
├── assets/
│   ├── sprites/         # Character/creature/tile images (PNG)
│   ├── maps/             # Map data files (e.g. Tiled .tmj exports, later)
│   └── audio/            # Music/SFX
└── data/                 # Game data: creature stats, move lists, save files
                           # (JSON recommended once you add these)
```

`assets/` and `data/` are automatically copied next to the compiled binary
on every build, so your code can load them with relative paths like
`"assets/sprites/player.png"` regardless of platform.

## Installing SDL2 (per platform)

You need SDL2, SDL2_image, and SDL2_ttf development libraries installed
before building.

### macOS (Homebrew)
```bash
brew install sdl2 sdl2_image sdl2_ttf cmake
```

### Linux / Raspberry Pi (Debian/Ubuntu/Raspberry Pi OS)
```bash
sudo apt update
sudo apt install libsdl2-dev libsdl2-image-dev libsdl2-ttf-dev cmake build-essential
```

### Windows
The simplest path is using [vcpkg](https://github.com/microsoft/vcpkg)
(Microsoft's package manager, works cleanly with CMake):
```powershell
git clone https://github.com/microsoft/vcpkg
.\vcpkg\bootstrap-vcpkg.bat
.\vcpkg\vcpkg install sdl2 sdl2-image sdl2-ttf
```
Then pass vcpkg's toolchain file to CMake in the build step below (see note).

## Building

### macOS / Linux / Raspberry Pi
```bash
mkdir build && cd build
cmake ..
cmake --build .
./RPGProject
```

### Windows (with vcpkg)
```powershell
mkdir build; cd build
cmake .. -DCMAKE_TOOLCHAIN_FILE=[path-to-vcpkg]/scripts/buildsystems/vcpkg.cmake
cmake --build .
.\RPGProject.exe
```

## Controls (current placeholder)
- Arrow keys — move the red square around
- Escape — quit

## Next steps (in build order)
1. Replace the placeholder square with a sprite loaded via SDL2_image.
2. Add a `TileMap` class that loads a grid from a data file and renders it.
3. Convert free movement to grid-locked movement (one tile per keypress).
4. Add collision (blocked tiles).
5. Add a day/time system (`<ctime>`) and an event scheduler.
6. Add save/load (JSON to `data/save.json`).
7. Add the battle system as a separate game state.
8. Networking, once everything above is solid.

## Copyright note
Do not use Pokémon names, creature designs, or ripped sprite/audio assets
from the original games — see the design discussion for details on what's
safe to build (original creatures/names/music, generic environment tiles,
genre mechanics like type advantages and turn-based battles).
