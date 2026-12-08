import json
import math
import random
import time
import tkinter as tk
from pathlib import Path


# ============================================================================
# GENERAL SETTINGS
# ============================================================================

TITLE = "NEON CAVERNS"
VERSION = "1.0"

SCREEN_WIDTH = 960
SCREEN_HEIGHT = 640
WORLD_WIDTH = 2400
WORLD_HEIGHT = 1800
WALL_SIZE = 42

FPS = 60
FRAME_TIME = 1 / FPS
WAVE_DURATION = 28
BOSS_WAVE = 5
LAST_WAVE = 10

SAVE_FILE = Path.home() / ".neon_caverns_simple_save.json"

# Colours used in menus and during the game.
BACKGROUND = "#070b18"
BACKGROUND_LIGHT = "#0d1730"
PANEL = "#101d38"
PANEL_LIGHT = "#192b4e"
BORDER = "#294774"
TEXT = "#e9f2ff"
MUTED = "#8da4c8"
DIM = "#536887"
CYAN = "#3de7ff"
BLUE = "#559dff"
PINK = "#ff4fa3"
RED = "#ff647c"
GREEN = "#7cff9b"
GOLD = "#ffd166"
ORANGE = "#ff9a4d"
PURPLE = "#bd8cff"
WHITE = "#ffffff"


# ============================================================================
# SMALL HELPER FUNCTIONS
# ============================================================================


def clamp(value, minimum, maximum):
    """Keep a number inside a range."""
    if value < minimum:
        return minimum
    if value > maximum:
        return maximum
    return value


def distance(x1, y1, x2, y2):
    """Return the distance between two points."""
    return math.hypot(x2 - x1, y2 - y1)


def normalize(x, y):
    """Return a vector with length 1."""
    length = math.hypot(x, y)
    if length == 0:
        return 0, 0
    return x / length, y / length


def world_to_screen(x, y, camera_x, camera_y):
    """Convert world coordinates to coordinates on the Tkinter canvas."""
    sx = x - camera_x + SCREEN_WIDTH / 2
    sy = y - camera_y + SCREEN_HEIGHT / 2
    return sx, sy


def circle_hits_rectangle(x, y, radius, rectangle):
    """Simple circle-versus-rectangle collision check."""
    left, top, right, bottom = rectangle
    closest_x = clamp(x, left, right)
    closest_y = clamp(y, top, bottom)
    dx = x - closest_x
    dy = y - closest_y
    return dx * dx + dy * dy < radius * radius


def format_time(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def draw_bar(canvas, x, y, width, height, value, maximum, color, label=""):
    """Draw a basic progress or health bar."""
    canvas.create_rectangle(
        x, y, x + width, y + height,
        fill="#080f20", outline=BORDER, width=1
    )
    if maximum > 0:
        fill_width = width * clamp(value / maximum, 0, 1)
    else:
        fill_width = 0
    if fill_width > 0:
        canvas.create_rectangle(
            x + 1, y + 1, x + fill_width, y + height - 1,
            fill=color, outline=""
        )
    if label:
        canvas.create_text(
            x + width / 2, y + height / 2,
            text=label, fill=WHITE, font=("Arial", 8, "bold")
        )


# ============================================================================
# SAVE DATA
# ============================================================================


class SaveData:
    """Loads and saves the best score.

    The save file is intentionally small. The old version also stored many
    achievements, unlocks and permanent upgrades. Those systems were removed
    to keep this version easier to understand.
    """

    def __init__(self):
        self.best_score = 0
        self.best_wave = 0
        self.load()

    def load(self):
        try:
            if SAVE_FILE.exists():
                with SAVE_FILE.open("r", encoding="utf-8") as file:
                    data = json.load(file)
                self.best_score = int(data.get("best_score", 0))
                self.best_wave = int(data.get("best_wave", 0))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            # A broken or missing save file should not stop the game.
            self.best_score = 0
            self.best_wave = 0

    def save(self):
        data = {
            "best_score": self.best_score,
            "best_wave": self.best_wave,
        }
        try:
            with SAVE_FILE.open("w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
        except OSError:
            # The game can still be played if saving is not possible.
            pass

    def update_record(self, score, wave):
        changed = False
        if score > self.best_score:
            self.best_score = score
            changed = True
        if wave > self.best_wave:
            self.best_wave = wave
            changed = True
        if changed:
            self.save()


