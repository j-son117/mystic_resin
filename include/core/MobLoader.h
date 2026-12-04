#pragma once
#include <string>
#include "core/MobDef.h"

// Reads data/mobs.json. Returns false (and says why) if the file is missing, is not valid JSON,
// or has no usable mobs. A bad entry (missing or duplicate id) is skipped with a message.
bool loadMobs(const std::string& path, MobDb& out);
