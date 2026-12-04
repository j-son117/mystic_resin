#include "core/WarLoader.h"
#include <nlohmann/json.hpp>
#include <fstream>
#include <iostream>
#include <map>

using json = nlohmann::json;

static bool readJson(const std::string& path, const char* who, json& out) {
    std::ifstream file(path);
    if (!file.is_open()) { std::cerr << who << ": could not open " << path << "\n"; return false; }
    try { file >> out; }
    catch (const std::exception& e) { std::cerr << who << ": bad JSON in " << path << " - " << e.what() << "\n"; return false; }
    return true;
}

bool loadWarData(const std::string& path, WarTuning& t, std::vector<std::pair<int, int>>& frontZones) {
    json root;
    if (!readJson(path, "loadWarData", root)) return false;
    if (!root.contains("war")) return true;                       // no war section: defaults, no fronts
    const auto& w = root["war"];

    if (w.contains("tuning")) {
        const auto& j = w["tuning"];
        t.skirmishSeconds  = j.value("skirmish_seconds",   t.skirmishSeconds);
        t.frontChance      = j.value("front_chance",       t.frontChance);
        t.squadShare       = j.value("squad_share",        t.squadShare);
        t.defenderBonus    = j.value("defender_bonus",     t.defenderBonus);
        t.loserCasualty    = j.value("loser_casualty",     t.loserCasualty);
        t.winnerCasualty   = j.value("winner_casualty",    t.winnerCasualty);
        t.levelBias        = j.value("level_bias",         t.levelBias);
        t.warXpWeight      = j.value("war_xp_weight",      t.warXpWeight);
        t.levelOverZone    = j.value("level_over_zone",    t.levelOverZone);
        t.maxLevel         = j.value("max_level",          t.maxLevel);
        t.winsPerElite     = j.value("wins_per_elite",     t.winsPerElite);
        t.frontFocusTiles  = j.value("front_focus_tiles",  t.frontFocusTiles);
        t.squadSpeedTiles  = j.value("squad_speed_tiles",  t.squadSpeedTiles);
    }

    frontZones.clear();
    if (w.contains("fronts"))
        for (const auto& f : w["fronts"]) frontZones.push_back({f.value("attacker", 0), f.value("defender", 0)});

    return true;
}

bool buildWar(const std::string& mapPath, const std::vector<std::pair<int, int>>& frontZones, std::vector<WarFront>& fronts) {
    json map;
    if (!readJson(mapPath, "buildWar", map)) return false;
    fronts.clear();
    if (!map.contains("layers")) return true;

    struct Rect { Vec2 pos, size; };
    std::map<int, Rect> zones;

    for (const auto& layer : map["layers"]) {
        if (!layer.contains("objects")) continue;
        for (const auto& o : layer["objects"]) {
            const std::string type = o.value("type", std::string());
            int zoneId = 0;
            if (o.contains("properties"))
                for (const auto& p : o["properties"])
                    if (p.value("name", std::string()) == "zone_id") zoneId = p.value("value", 0);

            if (type == "zone" && zoneId > 0 && o.value("width", 0.0) > 0.0) {
                zones[zoneId] = {{static_cast<float>(o.value("x", 0.0)), static_cast<float>(o.value("y", 0.0))},
                                 {static_cast<float>(o.value("width", 0.0)), static_cast<float>(o.value("height", 0.0))}};
            }
        }
    }

    for (const auto& fz : frontZones) {
        auto a = zones.find(fz.first), d = zones.find(fz.second);
        if (a == zones.end() || d == zones.end()) {
            std::cerr << "buildWar: zone " << fz.first << " or " << fz.second << " is not on the map; front skipped\n";
            continue;
        }
        WarFront f;
        f.attackerZone = fz.first; f.defenderZone = fz.second;
        f.pos = borderPoint(a->second.pos, a->second.size, d->second.pos, d->second.size);
        f.hasPos = true;
        fronts.push_back(f);
    }
    return true;
}
