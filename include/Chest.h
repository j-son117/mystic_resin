#pragma once
#include <string>
#include <vector>
#include "Vec2.h"

// A chest sitting on the map. It is PASSABLE: it has no collision, you just walk over it.
// This header has no SDL in it, so the rules below can be tested without a window.
struct Chest {
    std::string id;         // unique, e.g. "chest_z3_ruin_1_two_gate"
    std::string lootTable;  // which reward table to roll when opened (the reward code comes later)
    int  zoneId = 0;
    Vec2 pos;               // centre of the chest, world pixels
    int  closedTile = 0;    // 0-based tile index of the closed sprite; the open sprite is the NEXT tile
    bool opened = false;

    int tile() const { return opened ? closedTile + 1 : closedTile; }
};

class ChestSystem {
public:
    // How close (pixels, centre to centre) the player must be: about one tile, diagonals included.
    static constexpr float kReach = 48.0f;

    void add(Chest c)                  { m_chests.push_back(std::move(c)); }
    void clear()                       { m_chests.clear(); }
    const std::vector<Chest>& all() const { return m_chests; }

    // Index of the nearest chest that is still CLOSED and within reach of `from`, or -1.
    int nearestOpenable(Vec2 from, float reach = kReach) const;

    // Opens chest `index`. Returns the chest if it JUST opened, or nullptr if the index is bad or
    // it was already open (so a reward can only ever be given once).
    const Chest* open(int index);

    // nearestOpenable + open, in one go.
    const Chest* tryOpenNear(Vec2 from, float reach = kReach) { return open(nearestOpenable(from, reach)); }

private:
    std::vector<Chest> m_chests;
};
