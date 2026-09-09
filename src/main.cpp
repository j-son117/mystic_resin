#include "Game.h"

int main(int argc, char* argv[]) {
    Game game;

    if (!game.init("RPG Project", 800, 600)) {
        return 1;
    }

    game.run();
    game.shutdown();

    return 0;
}
