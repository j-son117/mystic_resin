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
        int m_width;
        int m_height;
};