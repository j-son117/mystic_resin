#pragma once
#include <string>
#include "core/Relations.h"

// Reads data/relations.json: {"factions": [{"name": "F1", "hostile_to_all": false}, ...], "hostile": [["F1", "F2"], ...]}
// Returns false (with a message on stderr) if the file is missing or broken.
bool loadRelations(const std::string& path, Relations& out);
