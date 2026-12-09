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


class Enemy:
    """A basic enemy class used for all enemy types.

    Each type changes a few values and has a small difference in behaviour.
    That is simpler than creating a separate class for every creature.
    """

    SETTINGS = {
        "chaser": {
            "health": 36,
            "speed": 95,
            "damage": 10,
            "radius": 14,
            "color": PINK,
            "xp": 4,
        },
        "runner": {
            "health": 19,
            "speed": 155,
            "damage": 7,
            "radius": 10,
            "color": ORANGE,
            "xp": 3,
        },
        "shooter": {
            "health": 30,
            "speed": 75,
            "damage": 8,
            "radius": 13,
            "color": PURPLE,
            "xp": 5,
        },
        "brute": {
            "health": 145,
            "speed": 48,
            "damage": 22,
            "radius": 23,
            "color": RED,
            "xp": 10,
        },
        "bomber": {
            "health": 42,
            "speed": 118,
            "damage": 24,
            "radius": 13,
            "color": ORANGE,
            "xp": 6,
        },
        "boss": {
            "health": 650,
            "speed": 65,
            "damage": 28,
            "radius": 39,
            "color": GOLD,
            "xp": 80,
        },
    }

    def __init__(self, x, y, kind="chaser", wave=1):
        self.x = x
        self.y = y
        self.kind = kind
        settings = self.SETTINGS[kind]

        scale = 1 + max(0, wave - 1) * 0.12
        if kind == "boss":
            scale = 1 + max(0, wave - 5) * 0.18

        self.max_health = settings["health"] * scale
        self.health = self.max_health
        self.speed = settings["speed"] * (1 + max(0, wave - 1) * 0.015)
        self.damage = settings["damage"] * (1 + max(0, wave - 1) * 0.04)
        self.radius = settings["radius"]
        self.color = settings["color"]
        self.xp_value = settings["xp"]

        self.attack_timer = random.uniform(0.5, 1.5)
        self.contact_timer = 0
        self.flash = 0
        self.dead = False
        self.angle = 0
        self.age = 0

    @property
    def is_boss(self):
        return self.kind == "boss"

    def update_timers(self, dt):
        self.attack_timer = max(0, self.attack_timer - dt)
        self.contact_timer = max(0, self.contact_timer - dt)
        self.flash = max(0, self.flash - dt)
        self.age += dt

    def take_damage(self, amount):
        self.health -= amount
        self.flash = 0.08
        if self.health <= 0:
            self.health = 0
            self.dead = True
            return True
        return False


# ============================================================================
# WORLD GENERATION AND COLLISIONS
# ============================================================================


class World:
    """Creates obstacles and checks whether characters can move."""

    def __init__(self):
        self.obstacles = []
        self.generate()

    def generate(self):
        self.obstacles.clear()
        center_x = WORLD_WIDTH / 2
        center_y = WORLD_HEIGHT / 2

        # We do not place rocks directly around the starting position.
        attempts = 0
        while len(self.obstacles) < 42 and attempts < 1500:
            attempts += 1
            width = random.randint(55, 145)
            height = random.randint(45, 130)
            x = random.randint(WALL_SIZE + 70, WORLD_WIDTH - WALL_SIZE - width - 70)
            y = random.randint(WALL_SIZE + 70, WORLD_HEIGHT - WALL_SIZE - height - 70)

            middle_x = x + width / 2
            middle_y = y + height / 2
            if distance(middle_x, middle_y, center_x, center_y) < 260:
                continue

            rectangle = (x - 25, y - 25, x + width + 25, y + height + 25)
            overlaps = False
            for old in self.obstacles:
                old_rect = old.rectangle()
                if not (rectangle[2] < old_rect[0] or rectangle[0] > old_rect[2]
                        or rectangle[3] < old_rect[1] or rectangle[1] > old_rect[3]):
                    overlaps = True
                    break
            if not overlaps:
                self.obstacles.append(Obstacle(x, y, width, height))

    def collides(self, x, y, radius):
        if x - radius < WALL_SIZE:
            return True
        if y - radius < WALL_SIZE:
            return True
        if x + radius > WORLD_WIDTH - WALL_SIZE:
            return True
        if y + radius > WORLD_HEIGHT - WALL_SIZE:
            return True

        for obstacle in self.obstacles:
            if circle_hits_rectangle(x, y, radius, obstacle.rectangle()):
                return True
        return False

    def move(self, x, y, dx, dy, radius):
        """Move on the X and Y axes separately to slide along rocks."""
        new_x = x + dx
        if not self.collides(new_x, y, radius):
            x = new_x

        new_y = y + dy
        if not self.collides(x, new_y, radius):
            y = new_y

        return x, y

    def random_open_position(self, center=None, minimum_distance=0):
        for _ in range(250):
            x = random.randint(WALL_SIZE + 80, WORLD_WIDTH - WALL_SIZE - 80)
            y = random.randint(WALL_SIZE + 80, WORLD_HEIGHT - WALL_SIZE - 80)
            if center is not None:
                if distance(x, y, center[0], center[1]) < minimum_distance:
                    continue
            if not self.collides(x, y, 24):
                return x, y
        return WORLD_WIDTH / 2, WORLD_HEIGHT / 2


# ============================================================================
# GAME RULES AND UPGRADES
# ============================================================================


UPGRADES = [
    {
        "name": "STRONGER SHOTS",
        "description": "Deal 25% more damage.",
        "key": "damage",
    },
    {
        "name": "FASTER TRIGGER",
        "description": "Shoot 20% faster.",
        "key": "fire_rate",
    },
    {
        "name": "QUICK FEET",
        "description": "Move 12% faster.",
        "key": "speed",
    },
    {
        "name": "EXTRA PLATING",
        "description": "Gain 20 maximum health and heal 20.",
        "key": "health",
    },
    {
        "name": "DOUBLE TAP",
        "description": "Fire one extra bullet each time.",
        "key": "bullets",
    },
    {
        "name": "FIELD MEDIC",
        "description": "Restore 35 health right now.",
        "key": "heal",
    },
    {
        "name": "HOT AMMO",
        "description": "Your bullets travel 15% faster.",
        "key": "bullet_speed",
    },
]


class GameModel:
    """All the rules of the game, without any Tkinter drawing code."""

    def __init__(self, difficulty="normal"):
        self.difficulty = difficulty
        self.difficulty_scale = {
            "easy": 0.8,
            "normal": 1.0,
            "hard": 1.25,
        }.get(difficulty, 1.0)

        self.world = World()
        self.player = Player(WORLD_WIDTH / 2, WORLD_HEIGHT / 2)

        self.enemies = []
        self.projectiles = []
        self.pickups = []
        self.particles = []
        self.floating_texts = []
        self.barrels = []

        # Barrels are placed once at the start of a run.
        for _ in range(9):
            bx, by = self.world.random_open_position(
                center=(self.player.x, self.player.y), minimum_distance=220
            )
            self.barrels.append(Barrel(bx, by))

        self.wave = 1
        self.wave_time = 0
        self.spawn_timer = 1.0
        self.boss_created = False
        self.boss_defeated = False

        self.score = 0
        self.kills = 0
        self.elapsed = 0
        self.level_up = False
        self.upgrade_choices = []
        self.game_over = False
        self.victory = False
        self.paused = False

        self.message = ""
        self.message_time = 0

        # Small extra systems: a kill combo and a charged special attack.
        self.combo = 0
        self.combo_timer = 0
        self.shockwaves = []

    # ------------------------------------------------------------------
    # Basic state changes
    # ------------------------------------------------------------------

    def show_message(self, message, seconds=1.8):
        self.message = message
        self.message_time = seconds

    def add_float(self, x, y, message, color=WHITE):
        self.floating_texts.append(FloatingText(x, y, message, color))

    def add_particle(self, x, y, color, count=8, speed=130):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            velocity = random.uniform(speed * 0.3, speed)
            self.particles.append(Particle(
                x, y, color,
                math.cos(angle) * velocity,
                math.sin(angle) * velocity,
                life=random.uniform(0.2, 0.55),
                size=random.uniform(2, 4)
            ))

    def start_level_up(self):
        self.level_up = True
        possible = UPGRADES[:]
        random.shuffle(possible)
        self.upgrade_choices = possible[:3]
        self.show_message("LEVEL UP! Choose an upgrade.", 2)

    def choose_upgrade(self, index):
        if not self.level_up:
            return
        if index < 0 or index >= len(self.upgrade_choices):
            return

        upgrade = self.upgrade_choices[index]
        key = upgrade["key"]
        player = self.player

        if key == "damage":
            player.damage *= 1.25
        elif key == "fire_rate":
            player.fire_rate *= 1.2
        elif key == "speed":
            player.speed *= 1.12
        elif key == "health":
            player.max_health += 20
            player.heal(20)
        elif key == "bullets":
            player.bullet_count = min(5, player.bullet_count + 1)
        elif key == "heal":
            player.heal(35)
        elif key == "bullet_speed":
            player.bullet_speed *= 1.15

        self.level_up = False
        self.upgrade_choices = []
        self.show_message(upgrade["name"], 1.2)

    def begin_next_wave(self):
        self.wave += 1
        self.wave_time = 0
        self.spawn_timer = 0.8
        self.boss_created = False
        self.boss_defeated = False
        self.show_message("WAVE " + str(self.wave), 2)

    # ------------------------------------------------------------------
    # Explosive barrels
    # ------------------------------------------------------------------

    def explode_barrel(self, barrel):
        if barrel.dead:
            return
        barrel.dead = True
        radius = 155
        self.add_particle(barrel.x, barrel.y, ORANGE, 32, 270)
        self.shockwaves.append([barrel.x, barrel.y, 0, radius, 0.35])
        self.add_float(barrel.x, barrel.y - 25, "BOOM!", ORANGE)

        for enemy in self.enemies:
            if enemy.dead:
                continue
            if distance(barrel.x, barrel.y, enemy.x, enemy.y) <= radius:
                if enemy.take_damage(90):
                    self.enemy_died(enemy)

        # Standing too close to an exploding barrel is dangerous.
        if distance(barrel.x, barrel.y, self.player.x, self.player.y) < radius:
            self.player.take_damage(22)

    def update_barrels(self, dt):
        for barrel in self.barrels:
            barrel.update(dt)

    # ------------------------------------------------------------------
    # Special attack
    # ------------------------------------------------------------------

    def activate_nova(self):
        """Damage enemies around the player when the charge bar is full."""
        if self.player.nova_charge < 100:
            self.show_message("NOVA IS NOT READY", 0.8)
            return False

        self.player.nova_charge = 0
        center_x = self.player.x
        center_y = self.player.y
        blast_radius = 270
        self.shockwaves.append([center_x, center_y, 0, blast_radius, 0.4])
        self.add_particle(center_x, center_y, CYAN, 45, 320)

        for enemy in self.enemies:
            if enemy.dead:
                continue
            enemy_distance = distance(
                center_x, center_y, enemy.x, enemy.y
            )
            if enemy_distance <= blast_radius:
                damage = self.player.damage * 4.5
                if enemy.take_damage(damage):
                    self.enemy_died(enemy)
                else:
                    # The blast also pushes enemies away a little.
                    dx, dy = normalize(enemy.x - center_x, enemy.y - center_y)
                    enemy.x, enemy.y = self.world.move(
                        enemy.x, enemy.y,
                        dx * 35, dy * 35, enemy.radius
                    )

        self.show_message("NOVA RELEASED!", 1.5)
        return True

    def update_shockwaves(self, dt):
        for wave in self.shockwaves:
            wave[2] = min(wave[3], wave[2] + 850 * dt)
            wave[4] -= dt
        self.shockwaves = [wave for wave in self.shockwaves if wave[4] > 0]

    # ------------------------------------------------------------------
    # Creating enemies and pickups
    # ------------------------------------------------------------------

    def choose_enemy_type(self):
        if self.wave < 2:
            return "chaser"
        if self.wave < 4:
            return random.choice(("chaser", "runner"))
        if self.wave < 6:
            return random.choice(("chaser", "runner", "shooter", "bomber"))
        return random.choices(
            ("chaser", "runner", "shooter", "brute", "bomber"),
            weights=(4, 3, 2, 1, 2),
            k=1
        )[0]

    def spawn_enemy(self, kind=None):
        if len(self.enemies) >= 30 and kind != "boss":
            return

        x, y = self.world.random_open_position(
            center=(self.player.x, self.player.y), minimum_distance=360
        )
        if kind is None:
            kind = self.choose_enemy_type()

        enemy = Enemy(x, y, kind, self.wave)
        enemy.health *= self.difficulty_scale
        enemy.max_health *= self.difficulty_scale
        enemy.damage *= self.difficulty_scale
        self.enemies.append(enemy)

    def spawn_boss(self):
        self.spawn_enemy("boss")
        self.boss_created = True
        self.show_message("A CAVERN GUARDIAN HAS ARRIVED!", 3)

    def enemy_died(self, enemy):
        self.kills += 1

        # Consecutive kills increase the score bonus for a short time.
        self.combo += 1
        self.combo_timer = 3.0
        multiplier = min(3.0, 1.0 + (self.combo - 1) * 0.1)
        self.score += int((10 + self.wave * 2) * multiplier)

        # Bosses give more energy than normal enemies.
        if enemy.is_boss:
            self.player.nova_charge = min(100, self.player.nova_charge + 35)
        else:
            self.player.nova_charge = min(100, self.player.nova_charge + 12)

        self.add_particle(enemy.x, enemy.y, enemy.color, 14, 190)
        self.add_float(enemy.x, enemy.y - enemy.radius, "+" + str(enemy.xp_value), CYAN)
        self.pickups.append(Pickup(enemy.x, enemy.y, "xp", enemy.xp_value))

        if random.random() < 0.08 and not enemy.is_boss:
            self.pickups.append(Pickup(enemy.x + 10, enemy.y, "health", 18))

        if enemy.is_boss:
            self.boss_defeated = True
            self.score += 500
            self.show_message("GUARDIAN DEFEATED!", 3)
            if self.wave >= LAST_WAVE:
                self.victory = True

    # ------------------------------------------------------------------
    # Player movement and shooting
    # ------------------------------------------------------------------

