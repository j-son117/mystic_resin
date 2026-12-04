#pragma once
#include <string>
#include "core/ClassDef.h"

// Reads data/classes.json: the list of damage types, then the classes.
// Returns false (and prints why) if the file is missing, is not valid JSON, or defines no classes.
// Mistakes inside one class (unknown damage type, duplicate id) are reported and skipped.
bool loadClasses(const std::string& path, DamageTypeTable& types, ClassDb& classes);
