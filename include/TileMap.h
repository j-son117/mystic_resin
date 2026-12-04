#pragma once

#include <SDL.h>
#include <string>
#include <vector>
#include "World.h"

class TileMap : public IWorld {
    public:
        static constexpr int TILE_SIZE = 32; // Size of each tile in pixels
        TileMap();
        ~TileMap();

        bool load(SDL_Renderer* renderer, const std::string& mapPath);
        void render(SDL_Renderer* renderer, int cameraX, int cameraY) const;
        // Draw ONE tile from the tileset (0-based index) with its top-left corner at a world position.
        // Used for things that aren't part of the ground grid, like chests.
        void drawTile(SDL_Renderer* renderer, int tileIndex, int worldX, int worldY, int cameraX, int cameraY) const;
        bool isWalkable(int tileX, int tileY) const;

        // IWorld: pixel-based queries used by the player and projectiles.
        bool boxBlocksMovement(float cx, float cy, float hw, float hh) const override;
        bool pointBlocksProjectile(float x, float y) const override;

        int widthInTiles() const { return m_width; }
        int heightInTiles() const { return m_height; }
    private:
        SDL_Texture* m_tilesetTexture = nullptr;
        int m_tilesetColumns = 0; // how many tiles wide the tileset image is
        int m_width = 0;   // map width in tiles
        int m_height = 0;  // map height in tiles

        std::vector<int> m_groundTiles;     // tile index per cell, -1 = empty
        std::vector<bool> m_collisionTiles; // true = blocked for WALKING, per cell
        std::vector<bool> m_sightTiles;     // true = blocks PROJECTILES, per cell
        
};