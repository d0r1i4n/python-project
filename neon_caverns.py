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

    def get_movement(self, keys):
        dx = 0
        dy = 0
        if "w" in keys or "up" in keys:
            dy -= 1
        if "s" in keys or "down" in keys:
            dy += 1
        if "a" in keys or "left" in keys:
            dx -= 1
        if "d" in keys or "right" in keys:
            dx += 1
        return normalize(dx, dy)

    def update_player(self, dt, keys, aim_x, aim_y, firing):
        player = self.player
        player.update_timers(dt)
        dx, dy = self.get_movement(keys)

        if "space" in keys and player.dash_cooldown <= 0:
            if dx == 0 and dy == 0:
                dx = math.cos(player.facing)
                dy = math.sin(player.facing)
            player.start_dash(dx, dy)

        if player.dash_time > 0:
            move_speed = player.speed * 3.2
            dx = player.dash_x
            dy = player.dash_y
        else:
            move_speed = player.speed

        player.x, player.y = self.world.move(
            player.x, player.y,
            dx * move_speed * dt,
            dy * move_speed * dt,
            player.radius
        )

        if firing:
            player.shoot(aim_x, aim_y, self.projectiles)

        player.facing = math.atan2(aim_y - player.y, aim_x - player.x)

        if dx or dy:
            if random.random() < dt * 10:
                self.particles.append(Particle(
                    player.x - dx * 10,
                    player.y - dy * 10,
                    BLUE,
                    -dx * 25 + random.uniform(-10, 10),
                    -dy * 25 + random.uniform(-10, 10),
                    life=0.22,
                    size=2
                ))

    # ------------------------------------------------------------------
    # Enemy movement and attacks
    # ------------------------------------------------------------------

    def move_enemy(self, enemy, dx, dy, dt):
        dx, dy = normalize(dx, dy)
        speed = enemy.speed
        step_x = dx * speed * dt
        step_y = dy * speed * dt
        new_x, new_y = self.world.move(
            enemy.x, enemy.y, step_x, step_y, enemy.radius
        )

        # If a rock blocks the direct path, try moving sideways.
        if abs(new_x - enemy.x) < 0.01 and abs(new_y - enemy.y) < 0.01:
            side_x, side_y = -dy, dx
            new_x, new_y = self.world.move(
                enemy.x, enemy.y,
                side_x * speed * dt,
                side_y * speed * dt,
                enemy.radius
            )

        enemy.x = new_x
        enemy.y = new_y

    def enemy_shoot(self, enemy):
        dx = self.player.x - enemy.x
        dy = self.player.y - enemy.y
        dx, dy = normalize(dx, dy)
        speed = 260 if enemy.kind != "boss" else 310
        damage = enemy.damage * 0.7
        color = ORANGE if enemy.kind == "boss" else PURPLE
        self.projectiles.append(Projectile(
            enemy.x + dx * (enemy.radius + 5),
            enemy.y + dy * (enemy.radius + 5),
            dx * speed,
            dy * speed,
            damage,
            team="enemy",
            color=color,
            radius=6,
            life=3
        ))

    def update_enemies(self, dt):
        for enemy in self.enemies:
            enemy.update_timers(dt)
            dx = self.player.x - enemy.x
            dy = self.player.y - enemy.y
            distance_to_player = math.hypot(dx, dy)
            enemy.angle = math.atan2(dy, dx)

            if enemy.kind == "shooter":
                # Shooters prefer to stay at a medium distance.
                if distance_to_player > 300:
                    self.move_enemy(enemy, dx, dy, dt)
                elif distance_to_player < 190:
                    self.move_enemy(enemy, -dx, -dy, dt)
                if enemy.attack_timer <= 0 and distance_to_player < 520:
                    self.enemy_shoot(enemy)
                    enemy.attack_timer = 1.8

            elif enemy.kind == "boss":
                if distance_to_player > 170:
                    self.move_enemy(enemy, dx, dy, dt)
                if enemy.attack_timer <= 0 and distance_to_player < 600:
                    self.enemy_shoot(enemy)
                    enemy.attack_timer = 1.05

            elif enemy.kind == "bomber":
                self.move_enemy(enemy, dx, dy, dt)
                if distance_to_player < 95:
                    # The bomber explodes once it gets close enough.
                    self.add_particle(enemy.x, enemy.y, ORANGE, 22, 230)
                    if distance_to_player < 125:
                        self.player.take_damage(enemy.damage)
                    enemy.dead = True
                    self.enemy_died(enemy)
                    continue

            else:
                self.move_enemy(enemy, dx, dy, dt)

            # Touching an enemy hurts the player.
            if distance_to_player < enemy.radius + self.player.radius:
                if enemy.contact_timer <= 0:
                    self.player.take_damage(enemy.damage)
                    enemy.contact_timer = 0.8
                    self.add_particle(
                        self.player.x, self.player.y, RED, 5, 100
                    )

    # ------------------------------------------------------------------
    # Projectile collision and enemy damage
    # ------------------------------------------------------------------

    def update_projectiles(self, dt):
        for projectile in self.projectiles:
            projectile.update(dt)
            if projectile.dead:
                continue

            if self.world.collides(
                projectile.x, projectile.y, projectile.radius
            ):
                projectile.dead = True
                self.add_particle(
                    projectile.x, projectile.y, projectile.color, 3, 70
                )
                continue

            if projectile.team == "player":
                barrel_hit = False
                for barrel in self.barrels:
                    if barrel.dead:
                        continue
                    if distance(projectile.x, projectile.y, barrel.x, barrel.y) < projectile.radius + barrel.radius:
                        barrel.health -= projectile.damage
                        barrel.flash = 0.12
                        projectile.dead = True
                        barrel_hit = True
                        self.add_particle(projectile.x, projectile.y, ORANGE, 4, 70)
                        if barrel.health <= 0:
                            self.explode_barrel(barrel)
                        break

                if barrel_hit:
                    continue

                for enemy in self.enemies:
                    if enemy.dead:
                        continue
                    hit_distance = distance(
                        projectile.x, projectile.y, enemy.x, enemy.y
                    )
                    if hit_distance < projectile.radius + enemy.radius:
                        died = enemy.take_damage(projectile.damage)
                        self.add_float(
                            enemy.x, enemy.y - enemy.radius,
                            str(int(projectile.damage)), GOLD
                        )
                        projectile.dead = True
                        self.add_particle(
                            projectile.x, projectile.y,
                            projectile.color, 4, 90
                        )
                        if died:
                            self.enemy_died(enemy)
                        break
            else:
                hit_distance = distance(
                    projectile.x, projectile.y,
                    self.player.x, self.player.y
                )
                if hit_distance < projectile.radius + self.player.radius:
                    projectile.dead = True
                    self.player.take_damage(projectile.damage)
                    self.add_particle(
                        self.player.x, self.player.y, RED, 6, 110
                    )

        self.projectiles = [p for p in self.projectiles if not p.dead]

    # ------------------------------------------------------------------
    # Pickups and particles
    # ------------------------------------------------------------------

    def update_pickups(self, dt):
        player = self.player
        for pickup in self.pickups:
            pickup.update(dt)
            dx = player.x - pickup.x
            dy = player.y - pickup.y
            distance_to_player = math.hypot(dx, dy)

            # Pickups slowly move towards the player when close enough.
            if distance_to_player < 145 and distance_to_player > 1:
                dx, dy = normalize(dx, dy)
                pickup.x += dx * 300 * dt
                pickup.y += dy * 300 * dt

            if distance_to_player < player.radius + pickup.radius + 5:
                if pickup.kind == "xp":
                    got_level = player.add_xp(pickup.amount)
                    self.add_float(pickup.x, pickup.y, "+XP", CYAN)
                    self.score += pickup.amount
                    if got_level and not self.level_up:
                        self.start_level_up()
                elif pickup.kind == "health":
                    player.heal(pickup.amount)
                    self.add_float(pickup.x, pickup.y, "+HP", GREEN)
                    self.show_message("HEALTH RESTORED", 0.8)
                pickup.amount = 0

        self.pickups = [p for p in self.pickups if p.amount > 0]

    def update_particles(self, dt):
        for particle in self.particles:
            particle.update(dt)
        self.particles = [p for p in self.particles if p.life > 0]
        if len(self.particles) > 500:
            self.particles = self.particles[-500:]

    def update_floating_texts(self, dt):
        for item in self.floating_texts:
            item.update(dt)
        self.floating_texts = [
            item for item in self.floating_texts if item.life > 0
        ]

    # ------------------------------------------------------------------
    # Waves and full update
    # ------------------------------------------------------------------

    def update_wave(self, dt):
        self.wave_time += dt
        self.spawn_timer -= dt

        # A boss appears in every fifth wave.
        if self.wave % BOSS_WAVE == 0 and not self.boss_created:
            if self.wave_time >= 4:
                self.spawn_boss()

        if self.spawn_timer <= 0:
            if len(self.enemies) < 25 and not self.game_over:
                self.spawn_enemy()
            self.spawn_timer = max(0.28, 1.5 - self.wave * 0.07)

        # A boss wave stays active until its boss is defeated.
        if self.wave_time >= WAVE_DURATION:
            if self.wave % BOSS_WAVE == 0:
                boss_alive = any(e.is_boss and not e.dead for e in self.enemies)
                if self.boss_defeated or not boss_alive and self.boss_created:
                    self.begin_next_wave()
            else:
                self.begin_next_wave()

    def update(self, dt, keys, aim_x, aim_y, firing):
        if self.game_over or self.victory or self.paused or self.level_up:
            return

        dt = min(dt, 0.05)
        self.elapsed += dt
        self.message_time = max(0, self.message_time - dt)
        self.combo_timer = max(0, self.combo_timer - dt)
        if self.combo_timer == 0:
            self.combo = 0

        self.update_player(dt, keys, aim_x, aim_y, firing)
        self.update_wave(dt)
        self.update_enemies(dt)
        self.update_projectiles(dt)
        self.update_pickups(dt)
        self.update_particles(dt)
        self.update_floating_texts(dt)
        self.update_shockwaves(dt)
        self.update_barrels(dt)

        self.enemies = [e for e in self.enemies if not e.dead]

        if self.player.dead:
            self.game_over = True

        if self.wave >= LAST_WAVE and self.victory:
            self.game_over = False


# ============================================================================
# PART B - INTERFACE AND DRAWING
# ============================================================================


class GameRenderer:
    """Draws the world, player, enemies and menus on a Tkinter canvas.

    Keeping all drawing in this class means the game rules above do not need
    to know anything about Tkinter. That also makes the logic easier to test.
    """

    def __init__(self, canvas):
        self.canvas = canvas
        self.camera_x = WORLD_WIDTH / 2
        self.camera_y = WORLD_HEIGHT / 2
        self.background_dots = []
        self.make_background_dots()

    def make_background_dots(self):
        random.seed(7)
        for _ in range(180):
            self.background_dots.append((
                random.randint(0, WORLD_WIDTH),
                random.randint(0, WORLD_HEIGHT),
                random.choice((1, 2, 3))
            ))
        random.seed()

    def clear(self):
        self.canvas.delete("all")

    def text(self, x, y, value, size=14, color=TEXT, bold=False,
             anchor="center"):
        style = "bold" if bold else "normal"
        self.canvas.create_text(
            x, y, text=value, fill=color,
            font=("Arial", size, style), anchor=anchor
        )

    def panel(self, x1, y1, x2, y2, color=PANEL, outline=BORDER):
        self.canvas.create_rectangle(
            x1, y1, x2, y2, fill=color, outline=outline, width=2
        )

    def draw_background(self, model):
        self.camera_x = model.player.x
        self.camera_y = model.player.y
        canvas = self.canvas
        canvas.create_rectangle(
            0, 0, SCREEN_WIDTH, SCREEN_HEIGHT,
            fill=BACKGROUND, outline=""
        )

        # The grid helps show that the camera moves around a larger world.
        grid_size = 80
        start_x = int((self.camera_x - SCREEN_WIDTH / 2) // grid_size) * grid_size
        start_y = int((self.camera_y - SCREEN_HEIGHT / 2) // grid_size) * grid_size
        for world_x in range(start_x, start_x + SCREEN_WIDTH + grid_size * 2, grid_size):
            sx, _ = world_to_screen(world_x, self.camera_y, self.camera_x, self.camera_y)
            canvas.create_line(sx, 0, sx, SCREEN_HEIGHT, fill="#0c1930")
        for world_y in range(start_y, start_y + SCREEN_HEIGHT + grid_size * 2, grid_size):
            _, sy = world_to_screen(self.camera_x, world_y, self.camera_x, self.camera_y)
            canvas.create_line(0, sy, SCREEN_WIDTH, sy, fill="#0c1930")

        # Some tiny stars and dots are placed in the cavern background.
        for x, y, size in self.background_dots:
            sx, sy = world_to_screen(x, y, self.camera_x, self.camera_y)
            if -5 < sx < SCREEN_WIDTH + 5 and -5 < sy < SCREEN_HEIGHT + 5:
                canvas.create_oval(
                    sx - size, sy - size, sx + size, sy + size,
                    fill="#172b4b", outline=""
                )

        self.draw_world_border(model)
        self.draw_obstacles(model)

    def draw_world_border(self, model):
        left, top = world_to_screen(
            0, 0, self.camera_x, self.camera_y
        )
        right, bottom = world_to_screen(
            WORLD_WIDTH, WORLD_HEIGHT, self.camera_x, self.camera_y
        )

        self.canvas.create_rectangle(
            left, top, right, bottom,
            outline=BLUE, width=5
        )

        # A dark rectangle makes the thick cavern wall visible.
        if left < 0:
            self.canvas.create_rectangle(0, 0, min(SCREEN_WIDTH, -left), SCREEN_HEIGHT,
                                         fill="#030610", outline="")
        if top < 0:
            self.canvas.create_rectangle(0, 0, SCREEN_WIDTH, min(SCREEN_HEIGHT, -top),
                                         fill="#030610", outline="")

    def draw_obstacles(self, model):
        for obstacle in model.world.obstacles:
            x1, y1 = world_to_screen(
                obstacle.left, obstacle.top,
                self.camera_x, self.camera_y
            )
            x2, y2 = world_to_screen(
                obstacle.right, obstacle.bottom,
                self.camera_x, self.camera_y
            )
            if x2 < -10 or x1 > SCREEN_WIDTH + 10:
                continue
            if y2 < -10 or y1 > SCREEN_HEIGHT + 10:
                continue

            self.canvas.create_rectangle(
                x1 + 5, y1 + 7, x2 + 5, y2 + 7,
                fill="#030711", outline=""
            )
            self.canvas.create_rectangle(
                x1, y1, x2, y2,
                fill=obstacle.color,
                outline=obstacle.highlight,
                width=2
            )
            self.canvas.create_line(
                x1 + 8, y1 + 5, x2 - 8, y1 + 5,
                fill=obstacle.highlight, width=2
            )

    def draw_barrels(self, model):
        for barrel in model.barrels:
            if barrel.dead:
                continue
            x, y = world_to_screen(
                barrel.x, barrel.y, self.camera_x, self.camera_y
            )
            color = WHITE if barrel.flash > 0 else ORANGE
            radius = barrel.radius
            self.canvas.create_rectangle(
                x - radius, y - radius,
                x + radius, y + radius,
                fill="#47251d", outline=color, width=2
            )
            self.canvas.create_line(
                x - radius + 4, y, x + radius - 4, y,
                fill=ORANGE, width=3
            )
            self.canvas.create_text(
                x, y - 1, text="!", fill=WHITE,
                font=("Arial", 12, "bold")
            )
            if barrel.health < 35:
                draw_bar(
                    self.canvas, x - 17, y - 25, 34, 4,
                    barrel.health, 35, ORANGE
                )

    def draw_floating_texts(self, model):
        for item in model.floating_texts:
            x, y = world_to_screen(
                item.x, item.y, self.camera_x, self.camera_y
            )
            self.text(x, y, item.message, 9, item.color, True)

    def draw_particles(self, model):
        for particle in model.particles:
            x, y = world_to_screen(
                particle.x, particle.y,
                self.camera_x, self.camera_y
            )
            size = particle.size * max(0.2, particle.life / particle.max_life)
            self.canvas.create_oval(
                x - size, y - size, x + size, y + size,
                fill=particle.color, outline=""
            )

    def draw_shockwaves(self, model):
        for wave in model.shockwaves:
            x, y = world_to_screen(
                wave[0], wave[1], self.camera_x, self.camera_y
            )
            radius = wave[2]
            self.canvas.create_oval(
                x - radius, y - radius,
                x + radius, y + radius,
                outline=CYAN, width=3
            )

    def draw_pickups(self, model):
        for pickup in model.pickups:
            x, y = world_to_screen(
                pickup.x, pickup.y,
                self.camera_x, self.camera_y
            )
            pulse = math.sin(pickup.phase) * 2
            r = pickup.radius + pulse
            self.canvas.create_oval(
                x - r - 3, y - r - 3,
                x + r + 3, y + r + 3,
                outline=pickup.color, width=1
            )
            self.canvas.create_oval(
                x - r, y - r, x + r, y + r,
                fill=pickup.color, outline=""
            )

    def draw_projectiles(self, model):
        for projectile in model.projectiles:
            x, y = world_to_screen(
                projectile.x, projectile.y,
                self.camera_x, self.camera_y
            )
            r = projectile.radius
            self.canvas.create_oval(
                x - r - 2, y - r - 2,
                x + r + 2, y + r + 2,
                fill=projectile.color, outline=""
            )
            self.canvas.create_oval(
                x - r / 2, y - r / 2,
                x + r / 2, y + r / 2,
                fill=WHITE, outline=""
            )

    def draw_enemy(self, enemy):
        x, y = world_to_screen(
            enemy.x, enemy.y, self.camera_x, self.camera_y
        )
        r = enemy.radius
        color = WHITE if enemy.flash > 0 else enemy.color

        if enemy.kind == "runner":
            self.canvas.create_polygon(
                x, y - r - 2,
                x + r, y,
                x, y + r + 2,
                x - r, y,
                fill=color, outline=WHITE, width=1
            )
        elif enemy.kind == "shooter":
            self.canvas.create_rectangle(
                x - r, y - r, x + r, y + r,
                fill=color, outline=WHITE, width=1
            )
        elif enemy.kind == "bomber":
            self.canvas.create_polygon(
                x, y - r - 3,
                x + r + 3, y,
                x, y + r + 3,
                x - r - 3, y,
                fill=color, outline=WHITE, width=2
            )
            self.canvas.create_oval(
                x - 3, y - 3, x + 3, y + 3,
                fill=WHITE, outline=""
            )
        elif enemy.kind == "brute":
            self.canvas.create_polygon(
                x - r, y - r / 2,
                x - r / 2, y - r,
                x + r / 2, y - r,
                x + r, y - r / 2,
                x + r, y + r / 2,
                x + r / 2, y + r,
                x - r / 2, y + r,
                x - r, y + r / 2,
                fill=color, outline=WHITE, width=2
            )
        elif enemy.kind == "boss":
            self.canvas.create_oval(
                x - r - 7, y - r - 7,
                x + r + 7, y + r + 7,
                outline=GOLD, width=3
            )
            self.canvas.create_oval(
                x - r, y - r, x + r, y + r,
                fill=color, outline=WHITE, width=2
            )
            self.canvas.create_text(
                x, y, text="W", fill=BACKGROUND,
                font=("Arial", 20, "bold")
            )
        else:
            self.canvas.create_oval(
                x - r, y - r, x + r, y + r,
                fill=color, outline=WHITE, width=1
            )

        # A small health bar appears after the enemy is damaged.
        if enemy.health < enemy.max_health:
            bar_width = max(25, r * 2)
            draw_bar(
                self.canvas,
                x - bar_width / 2, y - r - 10,
                bar_width, 5,
                enemy.health, enemy.max_health,
                RED
            )

    def draw_enemies(self, model):
        for enemy in model.enemies:
            self.draw_enemy(enemy)

    def draw_player(self, model):
        player = model.player
        x, y = world_to_screen(
            player.x, player.y, self.camera_x, self.camera_y
        )

        if player.invulnerable > 0 and int(player.invulnerable * 15) % 2 == 0:
            color = WHITE
        else:
            color = CYAN

        # The triangle points in the direction of the mouse.
        angle = player.facing
        points = []
        for offset, radius in ((0, 21), (2.45, 15), (-2.45, 15)):
            a = angle + offset
            points.extend((
                x + math.cos(a) * radius,
                y + math.sin(a) * radius
            ))

        self.canvas.create_oval(
            x - 22, y - 22, x + 22, y + 22,
            outline="#1f8fae", width=2
        )
        self.canvas.create_polygon(
            points, fill=color, outline=WHITE, width=2
        )

    def draw_hud(self, model):
        player = model.player
        self.panel(15, 14, 270, 116, color="#0b1429")
        self.text(28, 27, "NEON CAVERNS", 12, CYAN, True, "w")
        self.text(28, 51, f"HP  {int(player.health)} / {int(player.max_health)}",
                  10, TEXT, True, "w")
        draw_bar(
            self.canvas, 28, 62, 225, 12,
            player.health, player.max_health, GREEN
        )
        self.text(28, 87, f"LVL {player.level}", 10, TEXT, True, "w")
        draw_bar(
            self.canvas, 83, 82, 170, 10,
            player.xp, player.next_xp, CYAN
        )
        self.text(28, 103, "NOVA", 8, PURPLE, True, "w")
        draw_bar(
            self.canvas, 75, 99, 178, 8,
            player.nova_charge, 100, PURPLE
        )

        self.panel(760, 14, 945, 108, color="#0b1429")
        self.text(775, 28, f"WAVE {model.wave}", 13, GOLD, True, "w")
        self.text(775, 52, f"SCORE  {model.score}", 11, TEXT, True, "w")
        self.text(775, 73, f"KILLS  {model.kills}", 11, TEXT, True, "w")
        self.text(775, 91, format_time(model.elapsed), 10, MUTED, False, "w")
        if model.combo > 1:
            self.text(875, 91, f"x{model.combo} COMBO", 9, GOLD, True, "e")

        boss = None
        for enemy in model.enemies:
            if enemy.is_boss:
                boss = enemy
                break
        if boss is not None:
            self.panel(250, 16, 710, 57, color="#180e21", outline=PURPLE)
            self.text(480, 27, "CAVERN GUARDIAN", 10, GOLD, True)
            draw_bar(
                self.canvas, 265, 38, 430, 10,
                boss.health, boss.max_health, RED
            )

        if model.message_time > 0 and model.message:
            self.text(
                SCREEN_WIDTH / 2, 90, model.message,
                17, GOLD, True
            )

    def draw_minimap(self, model):
        """A small map showing the player and nearby enemies."""
        map_x = 790
        map_y = 500
        map_width = 150
        map_height = 105
        self.canvas.create_rectangle(
            map_x, map_y, map_x + map_width, map_y + map_height,
            fill="#081126", outline=BORDER, width=2
        )

        scale_x = map_width / WORLD_WIDTH
        scale_y = map_height / WORLD_HEIGHT

        # Rocks are very small on the map, but still help show the layout.
        for obstacle in model.world.obstacles:
            x1 = map_x + obstacle.left * scale_x
            y1 = map_y + obstacle.top * scale_y
            x2 = map_x + obstacle.right * scale_x
            y2 = map_y + obstacle.bottom * scale_y
            self.canvas.create_rectangle(
                x1, y1, x2, y2, fill="#263b5d", outline=""
            )

        for enemy in model.enemies:
            ex = map_x + enemy.x * scale_x
            ey = map_y + enemy.y * scale_y
            color = GOLD if enemy.is_boss else RED
            size = 3 if enemy.is_boss else 2
            self.canvas.create_oval(
                ex - size, ey - size, ex + size, ey + size,
                fill=color, outline=""
            )

        px = map_x + model.player.x * scale_x
        py = map_y + model.player.y * scale_y
        self.canvas.create_oval(
            px - 3, py - 3, px + 3, py + 3,
            fill=CYAN, outline=WHITE
        )

    def draw_crosshair(self, mouse_x, mouse_y):
        size = 8
        self.canvas.create_oval(
            mouse_x - size, mouse_y - size,
            mouse_x + size, mouse_y + size,
            outline=CYAN, width=1
        )
        self.canvas.create_line(
            mouse_x - 13, mouse_y, mouse_x - 4, mouse_y,
            fill=CYAN
        )
        self.canvas.create_line(
            mouse_x + 4, mouse_y, mouse_x + 13, mouse_y,
            fill=CYAN
        )
        self.canvas.create_line(
            mouse_x, mouse_y - 13, mouse_x, mouse_y - 4,
            fill=CYAN
        )
        self.canvas.create_line(
            mouse_x, mouse_y + 4, mouse_x, mouse_y + 13,
            fill=CYAN
        )

    def draw_game(self, model, mouse_x, mouse_y):
        self.clear()
        self.draw_background(model)
        self.draw_barrels(model)
        self.draw_pickups(model)
        self.draw_projectiles(model)
        self.draw_enemies(model)
        self.draw_particles(model)
        self.draw_floating_texts(model)
        self.draw_shockwaves(model)
        self.draw_player(model)
        self.draw_hud(model)
        self.draw_minimap(model)
        self.draw_crosshair(mouse_x, mouse_y)

    # ------------------------------------------------------------------
    # Menu drawing
    # ------------------------------------------------------------------

    def draw_title(self, best_score, best_wave, difficulty):
        self.clear()
        self.canvas.create_rectangle(
            0, 0, SCREEN_WIDTH, SCREEN_HEIGHT,
            fill=BACKGROUND, outline=""
        )

        # Decorative rings behind the title.
        center_x = SCREEN_WIDTH / 2
        center_y = 220
        for radius, color, width in (
            (125, "#123d5a", 2),
            (105, "#17536c", 2),
            (80, "#1b7183", 1),
        ):
            self.canvas.create_oval(
                center_x - radius, center_y - radius,
                center_x + radius, center_y + radius,
                outline=color, width=width
            )

        self.text(center_x, 190, "NEON", 54, CYAN, True)
        self.text(center_x, 250, "CAVERNS", 46, PINK, True)
        self.text(center_x, 315, "SURVIVE THE DEPTHS", 14, MUTED, True)

        self.panel(315, 365, 645, 430, color=PANEL_LIGHT, outline=CYAN)
        self.text(center_x, 397, "PRESS ENTER TO START", 18, WHITE, True)
        self.text(center_x, 455, "WASD / ARROWS  -  MOVE", 11, MUTED)
        self.text(center_x, 480, "MOUSE  -  AIM     LEFT CLICK  -  SHOOT", 11, MUTED)
        self.text(center_x, 505, "SPACE  -  DASH     Q  -  NOVA     ESC  -  PAUSE", 11, MUTED)
        self.text(center_x, 535, "SHOOT THE ORANGE BARRELS TO DAMAGE GROUPS OF ENEMIES", 9, ORANGE)

        self.text(25, 600, f"BEST SCORE: {best_score}", 10, GOLD, True, "w")
        self.text(25, 620, f"BEST WAVE: {best_wave}", 10, GOLD, True, "w")
        self.text(935, 610, "DIFFICULTY", 9, MUTED, True, "e")
        self.text(935, 628, difficulty.upper() + "  (1 / 2 / 3)", 10, CYAN, True, "e")
        self.text(935, 20, "v" + VERSION, 9, DIM, False, "e")

    def draw_pause(self):
        self.canvas.create_rectangle(
            0, 0, SCREEN_WIDTH, SCREEN_HEIGHT,
            fill="#030712", stipple="gray50", outline=""
        )
        self.panel(300, 210, 660, 430, color=PANEL, outline=CYAN)
        self.text(480, 265, "PAUSED", 34, CYAN, True)
        self.text(480, 330, "PRESS P OR ESC TO CONTINUE", 12, TEXT)
        self.text(480, 365, "PRESS M TO RETURN TO MENU", 12, MUTED)

    def draw_upgrade_screen(self, model):
        self.canvas.create_rectangle(
            0, 0, SCREEN_WIDTH, SCREEN_HEIGHT,
            fill="#030712", stipple="gray50", outline=""
        )
        self.text(480, 125, "LEVEL UP!", 35, GOLD, True)
        self.text(480, 170, "CHOOSE ONE UPGRADE", 13, MUTED, True)

        positions = (145, 355, 565)
        for index, upgrade in enumerate(model.upgrade_choices):
            x = positions[index]
            self.panel(
                x, 235, x + 180, 420,
                color=PANEL_LIGHT,
                outline=(CYAN, PURPLE, PINK)[index]
            )
            self.text(x + 90, 285, str(index + 1), 28, GOLD, True)
            self.text(x + 90, 330, upgrade["name"], 13, WHITE, True)
            self.text(
                x + 90, 370, upgrade["description"],
                10, MUTED
            )
            self.text(x + 90, 395, "CLICK OR PRESS " + str(index + 1), 8, CYAN)

    def draw_end_screen(self, model, victory=False):
        self.clear()
        self.canvas.create_rectangle(
            0, 0, SCREEN_WIDTH, SCREEN_HEIGHT,
            fill=BACKGROUND, outline=""
        )
        if victory:
            title = "CAVERN CLEARED!"
            color = GOLD
            subtitle = "THE PRISM CORE IS SAFE."
        else:
            title = "RUN OVER"
            color = RED
            subtitle = "THE CAVERNS HAVE CLAIMED ANOTHER EXPLORER."

        self.text(480, 170, title, 38, color, True)
        self.text(480, 225, subtitle, 12, MUTED)
        self.panel(310, 280, 650, 440, color=PANEL)
        self.text(480, 320, f"SCORE: {model.score}", 20, WHITE, True)
        self.text(480, 360, f"WAVE REACHED: {model.wave}", 14, GOLD, True)
        self.text(480, 395, f"ENEMIES DEFEATED: {model.kills}", 12, MUTED)
        self.text(480, 480, "PRESS ENTER TO PLAY AGAIN", 13, CYAN, True)
        self.text(480, 515, "PRESS ESC TO RETURN TO THE TITLE SCREEN", 10, MUTED)


# ============================================================================
# PART B - INPUT, GAME FLOW AND WINDOW SETUP
# ============================================================================


class GameApp:
    """Connects the interface to the game model."""

    def __init__(self, root):
        self.root = root
        self.root.title(TITLE)
        self.root.resizable(False, False)
        self.root.configure(bg=BACKGROUND)

        self.canvas = tk.Canvas(
            root,
            width=SCREEN_WIDTH,
            height=SCREEN_HEIGHT,
            bg=BACKGROUND,
            highlightthickness=0
        )
        self.canvas.pack()

        self.renderer = GameRenderer(self.canvas)
        self.save_data = SaveData()
        self.model = None

        self.screen = "title"
        self.difficulty = "normal"
        self.difficulties = ("easy", "normal", "hard")

        self.keys = set()
        self.mouse_x = SCREEN_WIDTH / 2
        self.mouse_y = SCREEN_HEIGHT / 2
        self.mouse_down = False

        self.last_time = time.perf_counter()
        self.running = True

        self.bind_events()
        self.loop()

    # ------------------------------------------------------------------
    # Event bindings
    # ------------------------------------------------------------------

    def bind_events(self):
        self.root.bind("<KeyPress>", self.on_key_down)
        self.root.bind("<KeyRelease>", self.on_key_up)
        self.root.bind("<Motion>", self.on_mouse_move)
        self.root.bind("<ButtonPress-1>", self.on_mouse_down)
        self.root.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.canvas.focus_set()

    def on_key_down(self, event):
        key = event.keysym.lower()
        self.keys.add(key)

        if self.screen == "title":
            if key in ("return", "enter"):
                self.start_game()
            elif key in ("1", "2", "3"):
                self.difficulty = self.difficulties[int(key) - 1]

        elif self.screen == "playing":
            if key in ("escape", "p"):
                self.pause_game()
            elif key == "q" and self.model:
                self.model.activate_nova()
            elif key in ("1", "2", "3") and self.model and self.model.level_up:
                self.model.choose_upgrade(int(key) - 1)
                if not self.model.level_up:
                    self.screen = "playing"

        elif self.screen == "paused":
            if key in ("escape", "p", "return"):
                self.resume_game()
            elif key == "m":
                self.return_to_title()

        elif self.screen in ("gameover", "victory"):
            if key in ("return", "enter"):
                self.start_game()
            elif key == "escape":
                self.return_to_title()

        elif self.screen == "upgrade":
            if key in ("1", "2", "3") and self.model:
                self.model.choose_upgrade(int(key) - 1)
                if not self.model.level_up:
                    self.screen = "playing"

    def on_key_up(self, event):
        key = event.keysym.lower()
        self.keys.discard(key)

    def on_mouse_move(self, event):
        self.mouse_x = event.x
        self.mouse_y = event.y

    def on_mouse_down(self, event):
        self.mouse_x = event.x
        self.mouse_y = event.y
        self.mouse_down = True

        if self.screen == "title":
            self.start_game()
        elif self.screen == "upgrade" and self.model:
            index = self.upgrade_card_at(event.x, event.y)
            if index is not None:
                self.model.choose_upgrade(index)
                if not self.model.level_up:
                    self.screen = "playing"

    def on_mouse_up(self, event):
        self.mouse_down = False

    def upgrade_card_at(self, x, y):
        if not 235 <= y <= 420:
            return None
        cards = ((145, 325), (355, 535), (565, 745))
        for index, (left, right) in enumerate(cards):
            if left <= x <= right:
                return index
        return None

    # ------------------------------------------------------------------
    # Changing screens
    # ------------------------------------------------------------------

    def start_game(self):
        self.model = GameModel(self.difficulty)
        self.screen = "playing"
        self.keys.clear()
        self.mouse_down = False
        self.last_time = time.perf_counter()

    def pause_game(self):
        if self.model is None or self.model.level_up:
            return
        self.screen = "paused"
        self.model.paused = True
        self.mouse_down = False

    def resume_game(self):
        if self.model:
            self.model.paused = False
        self.screen = "playing"
        self.last_time = time.perf_counter()

    def return_to_title(self):
        if self.model:
            self.save_data.update_record(self.model.score, self.model.wave)
        self.model = None
        self.screen = "title"
        self.keys.clear()
        self.mouse_down = False

    # ------------------------------------------------------------------
    # Camera coordinates and update loop
    # ------------------------------------------------------------------

    def mouse_world_position(self):
        if self.model is None:
            return 0, 0
        world_x = self.mouse_x + self.model.player.x - SCREEN_WIDTH / 2
        world_y = self.mouse_y + self.model.player.y - SCREEN_HEIGHT / 2
        return world_x, world_y

    def update_game(self, dt):
        if self.model is None:
            return

        aim_x, aim_y = self.mouse_world_position()
        self.model.update(
            dt,
            self.keys,
            aim_x,
            aim_y,
            self.mouse_down
        )

        if self.model.level_up:
            self.screen = "upgrade"
        elif self.model.victory:
            self.screen = "victory"
            self.save_data.update_record(self.model.score, self.model.wave)
        elif self.model.game_over:
            self.screen = "gameover"
            self.save_data.update_record(self.model.score, self.model.wave)

    def loop(self):
        if not self.running:
            return

        now = time.perf_counter()
        dt = min(now - self.last_time, 0.05)
        self.last_time = now

        if self.screen == "playing":
            self.update_game(dt)

        self.draw()
        self.root.after(int(FRAME_TIME * 1000), self.loop)

    # ------------------------------------------------------------------
    # Drawing the current screen
    # ------------------------------------------------------------------

    def draw(self):
        if self.screen == "title":
            self.renderer.draw_title(
                self.save_data.best_score,
                self.save_data.best_wave,
                self.difficulty
            )
            return

        if self.model is None:
            return

        if self.screen in ("playing", "paused", "upgrade"):
            self.renderer.draw_game(
                self.model, self.mouse_x, self.mouse_y
            )

        if self.screen == "paused":
            self.renderer.draw_pause()
        elif self.screen == "upgrade":
            self.renderer.draw_upgrade_screen(self.model)
        elif self.screen == "gameover":
            self.renderer.draw_end_screen(self.model, False)
        elif self.screen == "victory":
            self.renderer.draw_end_screen(self.model, True)

    # ------------------------------------------------------------------
    # Closing the application
    # ------------------------------------------------------------------

    def close(self):
        self.running = False
        if self.model:
            self.save_data.update_record(self.model.score, self.model.wave)
        self.root.destroy()


# ============================================================================
# START THE GAME
# ============================================================================


def main():
    root = tk.Tk()
    GameApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
