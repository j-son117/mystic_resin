#include "TileMap.h"
#include <SDL_image.h>
#include <nlohmann/json.hpp>
#include <fstream>
#include <iostream>
#include <filesystem>

using json = nlohmann::json;

TileMap::TileMap() = default;

TileMap::~TileMap() {
    if (m_tilesetTexture) {
        SDL_DestroyTexture(m_tilesetTexture);
    }
}

bool TileMap::load(SDL_Renderer* renderer, const std::string& mapPath) {
    // --- Open and parse the file ---
    std::ifstream file(mapPath);
    if (!file.is_open()) {
        std::cerr << "TileMap: could not open " << mapPath << "\n";
        return false;
    }

    json mapJson;
    try {
        file >> mapJson;
    } catch (const std::exception& e) {
        std::cerr << "TileMap: failed to parse " << mapPath << " - " << e.what() << "\n";
        return false;
    }

    // --- Map dimensions (in tiles) ---
    m_width  = mapJson.value("width", 0);
    m_height = mapJson.value("height", 0);

    if (m_width <= 0 || m_height <= 0) {
        std::cerr << "TileMap: invalid map dimensions in " << mapPath << "\n";
        return false;
    }

    // --- Tileset (we only support one per map for now) ---
    if (!mapJson.contains("tilesets") || mapJson["tilesets"].empty()) {
        std::cerr << "TileMap: no tileset found in " << mapPath << "\n";
        return false;
    }
    const json& tileset = mapJson["tilesets"][0];

    m_tilesetColumns = tileset.value("columns", 1);
    std::string tilesetImageRelative = tileset.value("image", "");

    if (tilesetImageRelative.empty()) {
        std::cerr << "TileMap: tileset has no image path in " << mapPath << "\n";
        return false;
    }

    // The image path in the .tmj is relative to the .tmj file's folder,
    // so combine the map's folder with that relative path.
    std::filesystem::path mapDir = std::filesystem::path(mapPath).parent_path();
    std::filesystem::path tilesetImagePath = mapDir / tilesetImageRelative;

    m_tilesetTexture = IMG_LoadTexture(renderer, tilesetImagePath.string().c_str());
    if (!m_tilesetTexture) {
        std::cerr << "TileMap: failed to load tileset image "
                  << tilesetImagePath.string() << " - " << IMG_GetError() << "\n";
        return false;
    }

    // --- Layers ---
    m_groundTiles.assign(m_width * m_height, -1);
    m_collisionTiles.assign(m_width * m_height, false);

    if (!mapJson.contains("layers")) {
        std::cerr << "TileMap: no layers found in " << mapPath << "\n";
        return false;
    }

    for (const auto& layer : mapJson["layers"]) {
        std::string name = layer.value("name", "");
        if (!layer.contains("data")) continue;

        const auto& data = layer["data"];

        if (name == "ground") {
            for (size_t i = 0; i < data.size() && i < m_groundTiles.size(); ++i) {
                int gid = data[i].get<int>();
                // Tiled IDs are 1-based; 0 means "empty cell".
                m_groundTiles[i] = (gid == 0) ? -1 : (gid - 1);
            }
        } else if (name == "collision") {
            for (size_t i = 0; i < data.size() && i < m_collisionTiles.size(); ++i) {
                int gid = data[i].get<int>();
                m_collisionTiles[i] = (gid != 0); // any tile here = blocked
            }
        }
    }

    return true;
}

void TileMap::render(SDL_Renderer* renderer, int cameraX, int cameraY) const {
    if (!m_tilesetTexture) return;

    // Ask the renderer how big the window is so we can skip off-screen tiles.
    int screenW = 0, screenH = 0;
    SDL_GetRendererOutputSize(renderer, &screenW, &screenH);

    for (int y = 0; y < m_height; ++y) {
        for (int x = 0; x < m_width; ++x) {
            int tileIndex = m_groundTiles[y * m_width + x];
            if (tileIndex < 0) continue; // empty cell

            // Where this tile lives inside the tileset image.
            SDL_Rect srcRect {
                (tileIndex % m_tilesetColumns) * TILE_SIZE,
                (tileIndex / m_tilesetColumns) * TILE_SIZE,
                TILE_SIZE, TILE_SIZE
            };

            // Where to draw it on screen (shifted by the camera).
            SDL_Rect dstRect {
                x * TILE_SIZE - cameraX,
                y * TILE_SIZE - cameraY,
                TILE_SIZE, TILE_SIZE
            };

            // Skip tiles completely outside the window.
            if (dstRect.x + TILE_SIZE < 0 || dstRect.x > screenW) continue;
            if (dstRect.y + TILE_SIZE < 0 || dstRect.y > screenH) continue;

            SDL_RenderCopy(renderer, m_tilesetTexture, &srcRect, &dstRect);
        }
    }
}

bool TileMap::isWalkable(int tileX, int tileY) const {
    if (tileX < 0 || tileY < 0 || tileX >= m_width || tileY >= m_height) {
        return false; // out of bounds counts as blocked
    }
    return !m_collisionTiles[tileY * m_width + tileX];
}