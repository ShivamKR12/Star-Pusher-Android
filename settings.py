import os
import sys

# Display & Tile Constants
FPS = 30
TILEWIDTH = 50
TILEHEIGHT = 85
TILEFLOORHEIGHT = 40
OUTSIDE_DECORATION_PCT = 20

# Colors
BRIGHTBLUE = (0, 170, 255)
WHITE = (255, 255, 255)
GRAY = (100, 100, 100)
DARK_GRAY = (50, 50, 50)
BGCOLOR = BRIGHTBLUE
TEXTCOLOR = WHITE

# Direction Constants
UP = 'up'
DOWN = 'down'
LEFT = 'left'
RIGHT = 'right'

def resource_path(relative_path):
    """Get absolute path to resource."""
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, "assets", relative_path)

def get_save_path():
    """Returns a safe, writable path for saving data across desktop and mobile environments."""
    save_dir = os.path.join(os.path.expanduser("~"), ".starpusher")
    if not os.path.exists(save_dir):
        try:
            os.makedirs(save_dir)
        except OSError:
            save_dir = "." 
    return os.path.join(save_dir, "savegame.json")
