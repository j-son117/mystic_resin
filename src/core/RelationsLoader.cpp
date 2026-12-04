#include "core/RelationsLoader.h"
#include <fstream>
#include <iostream>
#include <nlohmann/json.hpp>

bool loadRelations(const std::string& path, Relations& out) {
    std::ifstream file(path);
    if (!file.is_open()) { std::cerr << "loadRelations: could not open " << path << "\n"; return false; }
    nlohmann::json root;
    try { file >> root; }
    catch (const std::exception& e) { std::cerr << "loadRelations: bad JSON in " << path << " - " << e.what() << "\n"; return false; }

    Relations r;
    if (root.contains("factions"))
        for (const auto& f : root["factions"]) r.addFaction(f.value("name", std::string()), f.value("hostile_to_all", false));
    if (root.contains("hostile"))
        for (const auto& pair : root["hostile"])
            if (pair.is_array() && pair.size() == 2) r.setHostile(pair[0].get<std::string>(), pair[1].get<std::string>());
    out = std::move(r);
    return true;
}
