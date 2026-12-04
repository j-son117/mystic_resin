#pragma once
#include <string>
#include "Chest.h"

// Reads the "chests" object layer of a Tiled .tmj map and fills `out`.
// Returns false if the file can't be read. A map with no "chests" layer is fine (zero chests).
bool loadChests(const std::string& mapPath, ChestSystem& out, int tileSize = 32);
