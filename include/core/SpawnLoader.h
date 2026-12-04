#pragma once
#include <string>
#include <vector>
#include "core/Spawner.h"

// A circle where nothing may spawn (an allied camp's safe area).
struct NoSpawnZone { Vec2 pos; float radiusPx = 0.0f; };

// Reads data/spawns.json: the swarm and spawn tuning.
// Returns false (and says why) if the file is missing or is not valid JSON; missing keys keep their defaults.
bool loadSpawnData(const std::string& path, SpawnTuning& tuning);

// Reads the map's `spawns` layer (faction_camp, camp_guard and world_spawn objects) and the allied camps
// in the `landmarks` layer (their safe areas become no-spawn zones). Positions are in world pixels.
bool loadCampsFromMap(const std::string& mapPath, float tileSize,
                      std::vector<CampDef>& camps, std::vector<WorldSpawnPoint>& worldPoints,
                      std::vector<NoSpawnZone>& noSpawn);
