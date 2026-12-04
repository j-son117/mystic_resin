#include "ChestLoader.h"
#include <nlohmann/json.hpp>
#include <fstream>
#include <iostream>

using json = nlohmann::json;

bool loadChests(const std::string& mapPath, ChestSystem& out, int tileSize) {
    std::ifstream file(mapPath);
    if (!file.is_open()) { std::cerr << "loadChests: could not open " << mapPath << "\n"; return false; }

    json map;
    try { file >> map; }
    catch (const std::exception& e) { std::cerr << "loadChests: bad JSON in " << mapPath << " - " << e.what() << "\n"; return false; }

    out.clear();
    if (!map.contains("layers")) return true;

    for (const auto& layer : map["layers"]) {
        if (layer.value("name", "") != "chests" || !layer.contains("objects")) continue;

        for (const auto& obj : layer["objects"]) {
            // Tiled "tile objects" store the tile in `gid` (1-based, top bits are flip flags).
            const long gid = obj.value("gid", 0L) & 0x0FFFFFFF;
            if (gid == 0) continue;

            Chest c;
            c.closedTile = static_cast<int>(gid) - 1;
            // A tile object's x,y is its BOTTOM-LEFT corner. We want the centre of the 1-tile chest.
            c.pos = { static_cast<float>(obj.value("x", 0.0) + tileSize * 0.5),
                      static_cast<float>(obj.value("y", 0.0) - tileSize * 0.5) };
            c.id = obj.value("name", "chest");

            if (obj.contains("properties")) {
                for (const auto& p : obj["properties"]) {
                    const std::string name = p.value("name", "");
                    if      (name == "chest_id")   c.id        = p.value("value", c.id);
                    else if (name == "loot_table") c.lootTable = p.value("value", std::string());
                    else if (name == "zone_id")    c.zoneId    = p.value("value", 0);
                }
            }
            out.add(std::move(c));
        }
    }
    return true;
}
