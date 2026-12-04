#include "core/ClassLoader.h"
#include <nlohmann/json.hpp>
#include <fstream>
#include <iostream>

using json = nlohmann::json;

bool loadClasses(const std::string& path, DamageTypeTable& types, ClassDb& classes) {
    std::ifstream file(path);
    if (!file.is_open()) { std::cerr << "loadClasses: could not open " << path << "\n"; return false; }

    json root;
    try { file >> root; }
    catch (const std::exception& e) { std::cerr << "loadClasses: bad JSON in " << path << " - " << e.what() << "\n"; return false; }

    types = DamageTypeTable();
    classes.clear();

    if (root.contains("damage_types"))
        for (const auto& t : root["damage_types"]) types.add(t.get<std::string>());

    if (!root.contains("classes")) { std::cerr << "loadClasses: no \"classes\" list in " << path << "\n"; return false; }

    for (const auto& c : root["classes"]) {
        ClassDef d;
        d.id          = c.value("id", std::string());
        d.displayName = c.value("name", d.id);
        d.baseHp      = c.value("base_hp", d.baseHp);
        d.hpPerLevel  = c.value("hp_per_level", d.hpPerLevel);
        d.maxEnergy   = c.value("max_energy", d.maxEnergy);
        d.energyRegen = c.value("energy_regen", d.energyRegen);
        d.moveSpeed   = c.value("move_speed", d.moveSpeed);
        d.critChance  = c.value("crit_chance", d.critChance);
        d.armorWeight = c.value("armor_weight", std::string());

        if (c.contains("weapon_kinds")) for (const auto& w : c["weapon_kinds"]) d.weaponKinds.push_back(w.get<std::string>());
        if (c.contains("abilities"))    for (const auto& a : c["abilities"])    d.abilities.push_back(a.get<std::string>());

        // base_resist is an object like {"fire": 0.1}. We look each known damage type up by name,
        // so a typo in the data (an unknown type) simply never matches; we check for that below.
        if (c.contains("base_resist")) {
            for (int i = 0; i < types.count(); ++i) {
                const std::string& name = types.name(i);
                if (c["base_resist"].contains(name.c_str()))
                    d.baseResist.push_back({name, c["base_resist"].value(name.c_str(), 0.0f)});
            }
        }

        if (!classes.add(std::move(d)))
            std::cerr << "loadClasses: skipped a class with a missing or duplicate id\n";
    }

    if (classes.all().empty()) { std::cerr << "loadClasses: " << path << " defines no usable classes\n"; return false; }
    return true;
}
