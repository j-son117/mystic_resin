#pragma once
#include <set>
#include <string>
#include <utility>

// ---------------------------------------------------------------------------------------------
// CORE (reusable): who attacks whom. Factions are just names. Nothing here knows about SDL, maps or
// any particular game's factions: the lists come from data/relations.json.
//
//   - two different factions are hostile if either is `hostileToAll` (wildlife, a rampaging boss),
//     or if the pair was listed as hostile.
//   - a faction is never hostile to itself, and an empty or unknown faction is hostile to nobody.
// ---------------------------------------------------------------------------------------------
class Relations {
public:
    void addFaction(const std::string& name, bool hostileToAll = false);
    void setHostile(const std::string& a, const std::string& b);        // both ways
    bool known(const std::string& name) const;
    bool hostile(const std::string& a, const std::string& b) const;
    void clear();

private:
    std::set<std::string> m_known;
    std::set<std::string> m_hostileToAll;
    std::set<std::pair<std::string, std::string>> m_pairs;              // stored with the smaller name first
};
