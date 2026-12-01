#pragma once

#include <SDL.h>
#include <string>
#include <vector>

class TileMap {
    public:
        static constexpr int TILE_SIZE = 32; // Size of each tile in pixels
        TileMap();
        ~TileMap();

        bool load(SDL_Renderer* renderer, const std::string& mapPath);
        void render(SDL_Renderer* renderer, int cameraX, int cameraY) const;
        bool isWalkable(int tileX, int tileY) const;

        int widthInTiles() const { return m_width; }
        int heightInTiles() const { return m_height; }
    private:
        SDL_Texture* m_tilesetTexture = nullptr;
        int m_tilesetColumns = 0; // how many tiles wide the tileset image is
        int m_width = 0;   // map width in tiles
        int m_height = 0;  // map height in tiles

        std::vector<int> m_groundTiles;     // tile index per cell, -1 = empty
        std::vector<bool> m_collisionTiles; // true = blocked, per cell
        
};