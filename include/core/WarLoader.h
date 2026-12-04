#pragma once
#include <string>
#include <utility>
#include <vector>
#include "core/WarSim.h"

// Reads the "war" section of data/spawns.json: the war tuning and which zone besieges which (attacker, defender). Returns false (and says why) if the file is missing or is not valid JSON;
// missing keys keep their defaults.
bool loadWarData(const std::string& path, WarTuning& tuning, std::vector<std::pair<int, int>>& frontZones);

// Reads the map and builds the fronts. A front's position is the middle of the shared border of its two zone
// rectangles. A front whose zone is missing from the map is skipped with a message.
bool buildWar(const std::string& mapPath, const std::vector<std::pair<int, int>>& frontZones, std::vector<WarFront>& fronts);
