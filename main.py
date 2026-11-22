# main.py
"""
IMPROVEMENTS TO BE MADE: 

1. [FIXED] Sometimes, the game is crashing on screen orientation change. Debug and find the reason for the random, inconsistent and existing Bug/Issue.
2. [FIXED] When converting the game to an .apk, upon changing the orientation of the screen, the game resetting back to the main menu/screen. It is also sometimes just straight up crashing, which needs to be looked into as well !
3. [FIXED] Add a button on main menu/screen to Quit/Close the game.
"""

from game import Game

def main():
    game = Game()
    game.run()

if __name__ == '__main__':
    main()
