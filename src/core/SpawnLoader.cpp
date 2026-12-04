#include "core/SpawnLoader.h"
#include <nlohmann/json.hpp>
#include <fstream>
#include <iostream>

using json = nlohmann::json;

static bool readJson(const std::string& path, const char* who, json& out) {
    std::ifstream file(path);
    if (!file.is_open()) { std::cerr << who << ": could not open " << path << "\n"; return false; }
    try { file >> out; }
    catch (const std::exception& e) { std::cerr << who << ": bad JSON in " << path << " - " << e.what() << "\n"; return false; }
    return true;
}

bool loadSpawnData(const std::string& path, SpawnTuning& t) {
    json root;
    if (!readJson(path, "loadSpawnData", root)) return false;
    if (root.contains("tuning")) {
        const auto& j = root["tuning"];
        t.intervalSeconds    = j.value("interval_seconds",      t.intervalSeconds);
        t.swarmMultiplier    = j.value("swarm_multiplier",      t.swarmMultiplier);
        t.swarmCapMult       = j.value("swarm_cap_mult",        t.swarmCapMult);
        t.capMultFromZone    = j.value("cap_mult_from_zone",    t.capMultFromZone);
        t.activateTiles      = j.value("activate_tiles",        t.activateTiles);
        t.minPlayerDistTiles = j.value("min_player_dist_tiles", t.minPlayerDistTiles);
        t.placementTries     = j.value("placement_tries",       t.placementTries);
    }
    return true;
}

// Tiled stores custom properties as a list of {name, value}; this finds one by name.
template <class T>
static T prop(const json& obj, const char* name, T fallback) {
    if (!obj.contains("properties")) return fallback;
    for (const auto& p : obj["properties"])
        if (p.value("name", std::string()) == name) return p.value("value", fallback);
    return fallback;
}

bool loadCampsFromMap(const std::string& mapPath, float tileSize,
                      std::vector<CampDef>& camps, std::vector<WorldSpawnPoint>& worldPoints,
                      std::vector<NoSpawnZone>& noSpawn) {
    json map;
    if (!readJson(mapPath, "loadCampsFromMap", map)) return false;
    camps.clear(); worldPoints.clear(); noSpawn.clear();
    if (!map.contains("layers")) return true;

    for (const auto& layer : map["layers"]) {
        const std::string name = layer.value("name", std::string());
        if (!layer.contains("objects")) continue;

        for (const auto& o : layer["objects"]) {
            const std::string type = o.value("type", std::string());
            Vec2 pos{static_cast<float>(o.value("x", 0.0)), static_cast<float>(o.value("y", 0.0))};

            if (name == "spawns" && type == "faction_camp") {
                CampDef c;
                c.id       = o.value("name", std::string());
                c.unit     = prop<std::string>(o, "unit", "");
                c.faction  = prop<std::string>(o, "faction", "");
                c.zoneId   = prop<int>(o, "zone_id", 0);
                c.pos      = pos;
                c.radiusPx = static_cast<float>(prop<int>(o, "radius_tiles", 6)) * tileSize;
                c.minLevel = prop<int>(o, "min_level", 1);
                c.maxLevel = prop<int>(o, "max_level", c.minLevel);
                c.maxMobs  = prop<int>(o, "max_mobs", 4);
                camps.push_back(std::move(c));
            } else if (name == "spawns" && type == "camp_guard") {
                CampDef c;                                    // a guard post: one mob, fixed spot, no swarm
                c.id        = o.value("name", std::string());
                c.unit      = prop<std::string>(o, "unit", "ally_knight");
                c.zoneId    = prop<int>(o, "zone_id", 0);
                c.pos       = pos;
                c.minLevel  = c.maxLevel = prop<int>(o, "level", 1);
                c.maxMobs   = 1;
                c.fixedPost = true;
                c.intervalSeconds = static_cast<float>(prop<int>(o, "respawn_seconds", 60));
                c.swarmMultiplier = 1;
                c.swarmCapMult    = 1.0f;
                if (prop<bool>(o, "respawn", true)) camps.push_back(std::move(c));
            } else if (name == "spawns" && type == "world_spawn") {
                WorldSpawnPoint w;                            // a fixed open-world spawn point
                w.id       = o.value("name", std::string());
                w.unit     = prop<std::string>(o, "unit", "");
                w.zoneId   = prop<int>(o, "zone_id", 0);
                w.pos      = pos;
                w.minLevel = prop<int>(o, "min_level", 1);
                w.maxLevel = prop<int>(o, "max_level", w.minLevel);
                w.faction  = prop<std::string>(o, "faction", "wildlife");
                w.roam     = prop<bool>(o, "roam", false);
                w.leashPx  = static_cast<float>(prop<int>(o, "leash_tiles", 8)) * tileSize;
                worldPoints.push_back(std::move(w));
            } else if (name == "landmarks" && type == "allied_camp") {
                noSpawn.push_back({pos, static_cast<float>(prop<int>(o, "safe_radius", 14)) * tileSize});
            }
        }
    }
    return true;
}
