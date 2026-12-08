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


# ============================================================================
# PART A - GAME LOGIC AND ENTITIES
# ============================================================================


class Obstacle:
    """A rectangular rock in the cavern."""

    def __init__(self, x, y, width, height, color=None):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.left = x
        self.top = y
        self.right = x + width
        self.bottom = y + height
        self.color = color or random.choice(("#172849", "#1b2d50", "#20365c"))
        self.highlight = random.choice(("#31517f", "#3b5d8c", "#4a6994"))

    def rectangle(self):
        return self.left, self.top, self.right, self.bottom


class Particle:
    """A small dot used for explosions and movement effects."""

    def __init__(self, x, y, color, vx=0, vy=0, life=0.5, size=3):
        self.x = x
        self.y = y
        self.color = color
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.size = size

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.96 ** (dt * 60)
        self.vy *= 0.96 ** (dt * 60)
        self.life -= dt


class FloatingText:
    """A short message that rises above an object and then disappears."""

    def __init__(self, x, y, message, color=WHITE, life=0.7):
        self.x = x
        self.y = y
        self.message = str(message)
        self.color = color
        self.life = life
        self.max_life = life

    def update(self, dt):
        self.y -= 28 * dt
        self.life -= dt


class Barrel:
    """An explosive barrel that can be destroyed by player bullets."""

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.radius = 17
        self.health = 35
        self.dead = False
        self.flash = 0

    def update(self, dt):
        self.flash = max(0, self.flash - dt)


class Projectile:
    """A bullet fired by the player or by an enemy."""

    def __init__(self, x, y, vx, vy, damage, team="player", color=CYAN,
                 radius=5, life=1.8):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.damage = damage
        self.team = team
        self.color = color
        self.radius = radius
        self.life = life
        self.dead = False

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        if self.life <= 0:
            self.dead = True


class Pickup:
    """An experience crystal or a health pack left by an enemy."""

    def __init__(self, x, y, kind="xp", amount=1):
        self.x = x
        self.y = y
        self.kind = kind
        self.amount = amount
        self.radius = 7 if kind == "xp" else 9
        self.phase = random.random() * math.tau

    @property
    def color(self):
        if self.kind == "health":
            return GREEN
        return CYAN

    def update(self, dt):
        self.phase += dt * 3


class Player:
    """The character controlled by the player."""

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.radius = 15

        self.max_health = 100
        self.health = 100
        self.speed = 245
        self.damage = 18
        self.fire_rate = 3.6
        self.bullet_speed = 620
        self.bullet_count = 1
        self.cooldown = 0
        self.invulnerable = 0
        self.dash_cooldown = 0
        self.dash_time = 0
        self.dash_x = 0
        self.dash_y = 0

        self.level = 1
        self.xp = 0
        self.next_xp = 20

        self.facing = 0
        self.dead = False

        # NOVA is charged by defeating enemies and can clear some space.
        self.nova_charge = 0

    def add_xp(self, amount):
        self.xp += amount
        if self.xp >= self.next_xp:
            self.xp -= self.next_xp
            self.level += 1
            self.next_xp = int(self.next_xp * 1.35 + 8)
            return True
        return False

    def heal(self, amount):
        self.health = min(self.max_health, self.health + amount)

    def take_damage(self, amount):
        if self.invulnerable > 0:
            return False
        self.health -= amount
        self.invulnerable = 0.8
        if self.health <= 0:
            self.health = 0
            self.dead = True
        return True

    def update_timers(self, dt):
        self.cooldown = max(0, self.cooldown - dt)
        self.invulnerable = max(0, self.invulnerable - dt)
        self.dash_cooldown = max(0, self.dash_cooldown - dt)
        self.dash_time = max(0, self.dash_time - dt)

    def start_dash(self, dx, dy):
        if self.dash_cooldown > 0:
            return False
        dx, dy = normalize(dx, dy)
        if dx == 0 and dy == 0:
            return False
        self.dash_x = dx
        self.dash_y = dy
        self.dash_time = 0.16
        self.dash_cooldown = 1.25
        self.invulnerable = max(self.invulnerable, 0.22)
        return True

    def shoot(self, aim_x, aim_y, projectiles):
        if self.cooldown > 0:
            return
        dx = aim_x - self.x
        dy = aim_y - self.y
        dx, dy = normalize(dx, dy)
        if dx == 0 and dy == 0:
            return

        self.facing = math.atan2(dy, dx)
        self.cooldown = 1 / max(0.5, self.fire_rate)

        # More than one bullet is an upgrade, so spread them slightly.
        spread = 0.12
        start = -(self.bullet_count - 1) / 2
        for i in range(self.bullet_count):
            angle = self.facing + (start + i) * spread
            vx = math.cos(angle) * self.bullet_speed
            vy = math.sin(angle) * self.bullet_speed
            projectiles.append(Projectile(
                self.x + math.cos(angle) * 18,
                self.y + math.sin(angle) * 18,
                vx, vy, self.damage,
                team="player", color=CYAN, radius=5, life=1.7
            ))


