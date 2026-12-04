#include "core/MobLoader.h"
#include <nlohmann/json.hpp>
#include <fstream>
#include <iostream>

using json = nlohmann::json;

bool loadMobs(const std::string& path, MobDb& out) {
    std::ifstream file(path);
    if (!file.is_open()) { std::cerr << "loadMobs: could not open " << path << "\n"; return false; }

    json root;
    try { file >> root; }
    catch (const std::exception& e) { std::cerr << "loadMobs: bad JSON in " << path << " - " << e.what() << "\n"; return false; }

    out.clear();
    if (!root.contains("mobs")) { std::cerr << "loadMobs: no \"mobs\" list in " << path << "\n"; return false; }

    for (const auto& m : root["mobs"]) {
        MobDef d;
        d.id             = m.value("id", std::string());
        d.displayName    = m.value("name", d.id);
        d.damageType     = m.value("damage_type", std::string());
        d.baseHp         = m.value("base_hp", d.baseHp);
        d.hpPerLevel     = m.value("hp_per_level", d.hpPerLevel);
        d.baseDamage     = m.value("base_damage", d.baseDamage);
        d.damagePerLevel = m.value("damage_per_level", d.damagePerLevel);
        d.modBase        = m.value("mod_base", d.modBase);
        d.modPerLevel    = m.value("mod_per_level", d.modPerLevel);
        d.faction        = m.value("faction", std::string());
        d.moveSpeed      = m.value("move_speed", d.moveSpeed);
        d.xpWeight       = m.value("xp_weight", d.xpWeight);
        d.ranged         = m.value("ranged", d.ranged);
        d.baseEnergy     = m.value("base_energy", d.baseEnergy);
        d.energyPerLevel = m.value("energy_per_level", d.energyPerLevel);
        d.energyRegen    = m.value("energy_regen", d.energyRegen);
        d.shotCost       = m.value("shot_cost", d.shotCost);
        d.senses.sightTiles    = m.value("sight_tiles",     d.senses.sightTiles);
        d.senses.fovDegrees    = m.value("fov_degrees",     d.senses.fovDegrees);
        d.senses.hearTiles     = m.value("hear_tiles",      d.senses.hearTiles);
        d.senses.hearDelay     = m.value("hear_delay",      d.senses.hearDelay);
        d.senses.giveUpSeconds = m.value("give_up_seconds", d.senses.giveUpSeconds);
        d.senses.alertTiles    = m.value("alert_tiles",     d.senses.alertTiles);
        d.senses.alertHopDelay = m.value("alert_hop_delay", d.senses.alertHopDelay);

        // "resist" is a list of {"type": name, "amount": number} entries; a name that is not in the
        // game's damage type list is ignored when a Mob is spawned.
        if (m.contains("resist"))
            for (const auto& r : m["resist"])
                d.baseResist.push_back({r.value("type", std::string()), r.value("amount", 0.0f)});

        if (!out.add(std::move(d))) std::cerr << "loadMobs: skipped a mob with a missing or duplicate id\n";
    }
    if (out.all().empty()) { std::cerr << "loadMobs: " << path << " defines no usable mobs\n"; return false; }
    return true;
}
