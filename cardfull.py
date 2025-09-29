import pygame
import random
import sys
import json
import os
import time
import math

# ==============================
#           CONFIG
# ==============================
# Window and game settings
WIDTH, HEIGHT = 900, 650
FPS = 30
CARD_WIDTH, CARD_HEIGHT = 100, 150
FONT_SIZE = 18
DAMAGE_FONT_SIZE = 36
TITLE_FONT_SIZE = 48
UPGRADE_COST = 100_000_000
MAX_UPGRADES = 50

# Color definitions
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (220, 30, 30)
DARK_RED = (120, 0, 0)
BLUE = (0, 0, 200)
GREEN = (0, 200, 0)
GRAY = (50, 50, 50)
YELLOW = (255, 215, 0)
DARKGRAY = (30, 30, 30)

# Initialize Pygame and Mixer
pygame.init()
pygame.mixer.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Card Battle RPG@PUK PUKUMPEE")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Arial", FONT_SIZE)
damage_font = pygame.font.SysFont("Arial", DAMAGE_FONT_SIZE, bold=True)
title_font = pygame.font.SysFont("Arial", TITLE_FONT_SIZE, bold=True)

# Directories
IMAGE_DIR = "card_images"
BACKGROUND_DIR = "backgrounds"
SOUND_DIR = "sounds"
DATA_FILE = "player_data.json"
image_cache = {}

# Ensure directories exist
for directory in [IMAGE_DIR, BACKGROUND_DIR, SOUND_DIR]:
    if not os.path.exists(directory):
        os.makedirs(directory)

# Load sound effects
sound_effects = {
    "attack": None,
    "card_select": None,
    "menu_click": None,
    "victory": None,
    "defeat": None
}
for sound_name in sound_effects:
    sound_path = os.path.join(SOUND_DIR, f"{sound_name}.wav")
    try:
        if os.path.exists(sound_path):
            sound_effects[sound_name] = pygame.mixer.Sound(sound_path)
            sound_effects[sound_name].set_volume(0.7)  # Set volume for sound effects
            print(f"Loaded sound: {sound_path}")
        else:
            print(f"Warning: Sound file {sound_path} does not exist")
    except pygame.error as e:
        print(f"Error loading sound {sound_path}: {e}")

# Background music files
bgm_files = {
    "title": os.path.join(SOUND_DIR, "menu_bgm.mp3"),
    "battle": os.path.join(SOUND_DIR, "battle_bgm.mp3"),
    "shop": os.path.join(SOUND_DIR, "shop_bgm.mp3"),
    "deck_select": os.path.join(SOUND_DIR, "deck_select_bgm.mp3")
}

# Audio helper functions
def play_background_music(screen_name):
    """Play background music for the specified screen."""
    if screen_name in bgm_files:
        try:
            if os.path.exists(bgm_files[screen_name]):
                pygame.mixer.music.load(bgm_files[screen_name])
                pygame.mixer.music.set_volume(0.5)  # Set volume for music
                pygame.mixer.music.play(-1)  # Loop indefinitely
                print(f"Playing background music: {bgm_files[screen_name]}")
            else:
                print(f"Warning: Music file {bgm_files[screen_name]} does not exist")
        except pygame.error as e:
            print(f"Error loading music {bgm_files[screen_name]}: {e}")

def cleanup_audio():
    """Stop all audio playback."""
    pygame.mixer.music.stop()
    pygame.mixer.quit()

# Background images
start_background = None
battle_background = None

def load_background_image(filename):
    """Load and scale background image, return None if failed."""
    try:
        path = os.path.join(BACKGROUND_DIR, filename)
        if os.path.exists(path):
            image = pygame.image.load(path).convert()
            image = pygame.transform.scale(image, (WIDTH, HEIGHT))
            return image
        else:
            print(f"Warning: Background file {path} does not exist")
            return None
    except pygame.error as e:
        print(f"Warning: Could not load background {filename}: {e}")
        return None

# Load backgrounds at startup
start_background = load_background_image("start_background.png")
battle_background = load_background_image("battle_background.png")

# ==============================
#       PLAYER DATA MANAGEMENT
# ==============================
def load_player_data():
    """Load player data from JSON file or create default data if file doesn't exist."""
    try:
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r") as f:
                data = json.load(f)
            defaults = {
                "money": 10_000_000,
                "battle_count": 0,
                "inventory": [],
                "deck": [],
                "free_cards": [],
                "upgrades": {}
            }
            for key, value in defaults.items():
                if key not in data:
                    data[key] = value
            if not data["free_cards"] and not data["inventory"]:
                data["free_cards"] = random.sample(range(0, 100), 10)
            return data
        else:
            free_cards = random.sample(range(0, 100), 10)
            return {
                "money": 10_000_000,
                "battle_count": 0,
                "inventory": [],
                "free_cards": free_cards,
                "deck": [],
                "upgrades": {}
            }
    except json.JSONDecodeError as e:
        print(f"Error loading player data: {e}")
        return {
            "money": 10_000_000,
            "battle_count": 0,
            "inventory": [],
            "free_cards": random.sample(range(0, 100), 10),
            "deck": [],
            "upgrades": {}
        }

def save_player_data(data):
    """Save player data to JSON file."""
    try:
        with open(DATA_FILE, "w") as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Error saving player data: {e}")

# ==============================
#         CARD TEMPLATES
# ==============================
card_templates = []
base_power = 50
base_resistance = 30
base_price = 10_000
max_price = 10_000_000
step_price = (max_price - base_price) // 99

# Generate regular hero cards (0-99)
for i in range(100):
    card_templates.append({
        "id": i,
        "name": f"Hero {i + 1}",
        "base_power": base_power + i * 10,
        "base_resistance": base_resistance + i * 5,
        "price": base_price + i * step_price
    })

# Generate special cards (100-109)
for i in range(100, 110):
    card_templates.append({
        "id": i,
        "name": f"Special {i - 99}",
        "base_power": 2500 + (i - 100) * 500,
        "base_resistance": 1200 + (i - 100) * 300,
        "price": 10_000_000
    })

def apply_upgrades(template, upgrades):
    """Apply upgrades to card template."""
    card_id = str(template["id"])
    power = template["base_power"]
    resistance = template["base_resistance"]
    power_boost = 0
    res_boost = 0
    if card_id in upgrades:
        power_boost = upgrades[card_id].get("power_boost", 0)
        res_boost = upgrades[card_id].get("res_boost", 0)
        power = int(power * (1 + power_boost / 100))
        resistance = int(resistance * (1 + res_boost / 100))
    return {
        "id": template["id"],
        "name": template["name"],
        "power": power,
        "resistance": resistance,
        "price": template["price"],
        "power_boost": power_boost,
        "res_boost": res_boost
    }

# ==============================
#        DAMAGE EFFECT
# ==============================
class DamageEffect:
    """Class to handle damage number display effect."""
    def __init__(self, x, y, damage):
        self.x = x + CARD_WIDTH // 2
        self.y = y
        self.damage = damage
        self.start_time = time.time()
        self.duration = 1.0

    def draw(self, surface):
        """Draw damage number with fading and floating effect."""
        elapsed = time.time() - self.start_time
        if elapsed > self.duration:
            return False
        alpha = int(255 * (1 - elapsed / self.duration))

        # Shadow
        shadow_text = damage_font.render(str(self.damage), True, DARK_RED)
        shadow_surf = pygame.Surface(shadow_text.get_size(), pygame.SRCALPHA)
        shadow_surf.blit(shadow_text, (0, 0))
        shadow_surf.set_alpha(alpha)
        surface.blit(shadow_surf, (self.x + 2, self.y - elapsed * 50 + 2))

        # Main damage text
        damage_text = damage_font.render(str(self.damage), True, RED)
        damage_surf = pygame.Surface(damage_text.get_size(), pygame.SRCALPHA)
        damage_surf.blit(damage_text, (0, 0))
        damage_surf.set_alpha(alpha)
        surface.blit(damage_surf, (self.x, self.y - elapsed * 50))
        return True

# ==============================
#         CARD CLASS
# ==============================
class Card:
    """Class representing a game card with attributes and behavior."""
    def __init__(self, template, x, y):
        self.id = template["id"]
        self.name = template["name"]
        self.power = template["power"]
        self.resistance = template["resistance"]
        self.price = template.get("price", 0)
        self.power_boost = template.get("power_boost", 0)
        self.res_boost = template.get("res_boost", 0)
        self.hp = self.power
        self.max_hp = self.power
        self.x = x
        self.y = y
        self.base_x = x
        self.base_y = y
        self.active = True
        self.damage_effects = []
        self.shake_duration = 0
        self.shake_magnitude = 5
        self.image = self.load_card_image()

    def load_card_image(self):
        """Load card image from file if it exists, otherwise return None."""
        image_path = os.path.join(IMAGE_DIR, f"{self.name}.png")
        if image_path in image_cache:
            return image_cache[image_path]
        
        if os.path.exists(image_path):
            try:
                image = pygame.image.load(image_path)
                image = pygame.transform.scale(image, (CARD_WIDTH, CARD_HEIGHT))
                image_cache[image_path] = image
                return image
            except pygame.error as e:
                print(f"Warning: Could not load image {image_path}: {e}")
                image_cache[image_path] = None
                return None
        else:
            print(f"Warning: Image file {image_path} does not exist")
            image_cache[image_path] = None
            return None

    def draw(self, surface):
        """Draw the card on the screen, using image if available, otherwise fallback to original pattern."""
        if not self.active:
            return

        offset_x = 0
        offset_y = 0
        if self.shake_duration > 0:
            offset_x = random.randint(-self.shake_magnitude, self.shake_magnitude)
            offset_y = random.randint(-self.shake_magnitude, self.shake_magnitude)
            self.shake_duration -= 1

        x = self.base_x + offset_x
        y = self.base_y + offset_y

        # Draw card image or fallback to original pattern
        if self.image is not None:
            surface.blit(self.image, (x, y))
            pygame.draw.rect(surface, GRAY, (x, y, CARD_WIDTH, CARD_HEIGHT), 2, border_radius=10)
        else:
            pygame.draw.rect(surface, WHITE, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
            pygame.draw.rect(surface, GRAY, (x, y, CARD_WIDTH, CARD_HEIGHT), 2, border_radius=10)
            fang_color = (200, 0, 0)
            fang_points = [
                (x + 10, y + 10),
                (x + 15, y + 25),
                (x + 20, y + 10),
                (x + 25, y + 25),
                (x + 30, y + 10)
            ]
            pygame.draw.lines(surface, fang_color, False, fang_points, 3)

        # Draw card stats
        name_text = font.render(self.name, True, BLACK)
        power_text = font.render(f"PWR: {int(self.power)} (+{self.power_boost}%)", True, RED)
        res_text = font.render(f"RES: {int(self.resistance)} (+{self.res_boost}%)", True, BLUE)
        price_text = font.render(f"${self.price:,}" if self.price > 0 else "Free", True, YELLOW)

        surface.blit(name_text, (x + 5, y + 5))
        surface.blit(power_text, (x + 5, y + 30))
        surface.blit(res_text, (x + 5, y + 55))
        surface.blit(price_text, (x + 5, y + CARD_HEIGHT - 30))

        # Draw HP bar
        bar_x = x + 5
        bar_y = y + CARD_HEIGHT - 15
        bar_width = CARD_WIDTH - 10
        bar_height = 10
        hp_ratio = max(self.hp / self.max_hp, 0)
        pygame.draw.rect(surface, RED, (bar_x, bar_y, bar_width, bar_height))
        pygame.draw.rect(surface, GREEN, (bar_x, bar_y, bar_width * hp_ratio, bar_height))

        # Draw damage effects
        self.damage_effects = [d for d in self.damage_effects if d.draw(surface)]

    def attack(self, other):
        """Perform attack on another card."""
        if self.active and other.active:
            damage = max(0, self.power - other.resistance)
            other.hp -= damage
            other.damage_effects.append(DamageEffect(other.x, other.y, damage))
            other.shake_duration = 8
            if sound_effects["attack"]:  # Play attack sound
                sound_effects["attack"].play()
            if other.hp <= 0:
                other.active = False

# ==============================
#         HELPER FUNCTIONS
# ==============================
def create_cards_by_ids(card_ids, y_pos, start_x=50, spacing=150):
    """Create card objects from a list of card IDs."""
    cards = []
    for i, cid in enumerate(card_ids):
        tpl = next((c for c in card_templates if c["id"] == cid), None)
        if tpl:
            upgraded_tpl = apply_upgrades(tpl, player_data.get("upgrades", {}))
            c = Card(upgraded_tpl, start_x + i * spacing, y_pos)
            cards.append(c)
    return cards

def scale_enemy_cards(card_ids, battle_count):
    """Scale enemy card stats based on battle count."""
    scaled_cards = []
    scale_factor = 1 + (battle_count * 0.15)
    for cid in card_ids:
        tpl = next((c for c in card_templates if c["id"] == cid), None)
        if tpl:
            new_tpl = tpl.copy()
            new_tpl["power"] = int(tpl["base_power"] * scale_factor)
            new_tpl["resistance"] = int(tpl["base_resistance"] * scale_factor)
            scaled_cards.append(new_tpl)
    return scaled_cards

def draw_text(surface, text, x, y, color=WHITE, center=False, font=font):
    """Draw text on the screen."""
    rendered = font.render(text, True, color)
    if center:
        rect = rendered.get_rect(center=(x, y))
        surface.blit(rendered, rect)
    else:
        surface.blit(rendered, (x, y))

# ==============================
#         TITLE SCREEN
# ==============================
def title_screen():
    """Modern Title Screen with deck validation, save/load, and engaging animations."""
    global player_data
    play_background_music("title")  # Play title music
    menu_items = ["Start", "New Game", "Settings", "Quit"]
    selected = 0
    notification = ""
    notification_timer = 0
    NOTIFICATION_DURATION = 2.0
    frame_count = 0
    blink_timer = 0
    blink_interval = 0.5
    show_text = True

    player_data = load_player_data()

    sample_card_ids = player_data["deck"] if player_data and player_data["deck"] else [100]
    sample_cards = create_cards_by_ids(sample_card_ids, HEIGHT // 2, start_x=WIDTH // 2, spacing=0)
    for card in sample_cards:
        card.x = WIDTH // 2
        card.y = HEIGHT // 2
        card.base_x = card.x
        card.base_y = card.y
        card.angle = 0

    gradient_surface = pygame.Surface((WIDTH, HEIGHT))
    
    button_gradient = pygame.Surface((100, 40))
    for y in range(40):
        r = 50 + (y / 40) * 50
        g = 100 + (y / 40) * 100
        b = 100 + (y / 40) * 50
        pygame.draw.line(button_gradient, (r, g, b), (0, y), (100, y))

    hover_gradient = pygame.Surface((110, 44))
    for y in range(44):
        r = 70 + (y / 44) * 70
        g = 120 + (y / 44) * 120
        b = 120 + (y / 44) * 70
        pygame.draw.line(hover_gradient, (r, g, b), (0, y), (110, y))

    particle_surface = pygame.Surface((10, 10), pygame.SRCALPHA)
    pygame.draw.circle(particle_surface, YELLOW, (5, 5), 5)

    while True:
        frame_count += 1
        blink_timer += 1 / FPS
        if blink_timer >= blink_interval:
            show_text = not show_text
            blink_timer = 0

        for y in range(HEIGHT):
            r = 30 + (y / HEIGHT) * 20 + math.sin(frame_count * 0.05) * 10
            g = 30 + (y / HEIGHT) * 20 + math.cos(frame_count * 0.05) * 10
            b = 50 + (y / HEIGHT) * 30 + math.sin(frame_count * 0.05 + 1) * 10
            pygame.draw.line(gradient_surface, (r, g, b), (0, y), (WIDTH, y))

        if start_background:
            screen.blit(start_background, (0, 0))
        else:
            screen.blit(gradient_surface, (0, 0))

        for i, card in enumerate(sample_cards):
            angle = frame_count * 0.05 + i * (2 * math.pi / len(sample_cards))
            card.angle = angle
            card.x = WIDTH // 2 + math.cos(angle) * 200
            card.y = HEIGHT // 2 + math.sin(angle) * 100
            rotated_image = pygame.transform.rotate(card.image if card.image else pygame.Surface((CARD_WIDTH, CARD_HEIGHT)), math.degrees(math.sin(angle) * 10))
            rot_rect = rotated_image.get_rect(center=(card.x, card.y))
            screen.blit(rotated_image, rot_rect)
            if random.random() < 0.2:
                screen.blit(particle_surface, (card.x + random.randint(-CARD_WIDTH // 2, CARD_WIDTH // 2), card.y + random.randint(-CARD_HEIGHT // 2, CARD_HEIGHT // 2)))

        pygame.draw.rect(screen, (10, 10, 10), (WIDTH // 2 - 150, 85, 300, 50), border_radius=10)
        draw_text(screen, "Card Battle RPG", WIDTH // 2, 100, YELLOW, center=True, font=title_font)

        if player_data:
            draw_text(screen, f"Money: ${player_data['money']:,}", 10, 60, YELLOW)
            draw_text(screen, f"Battles: {player_data['battle_count']}", 10, 90, WHITE)
            draw_text(screen, f"Deck: {len(player_data['deck'])}/5 cards", 10, 120, GREEN if len(player_data['deck']) == 5 else RED)

            featured_id = 108
            tpl = next((c for c in card_templates if c["id"] == featured_id), None)
            if tpl:
                upgraded_tpl = apply_upgrades(tpl, player_data["upgrades"])
                x = WIDTH - CARD_WIDTH - 50
                y = HEIGHT - CARD_HEIGHT - 100
                pygame.draw.rect(screen, (10, 10, 10), (x + 5, y + 5, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                image_path = os.path.join(IMAGE_DIR, f"{tpl['name']}.png")
                image = image_cache.get(image_path)
                if image is None and image_path not in image_cache:
                    try:
                        if os.path.exists(image_path):
                            image = pygame.image.load(image_path)
                            image = pygame.transform.scale(image, (CARD_WIDTH, CARD_HEIGHT))
                            image_cache[image_path] = image
                            print(f"Loaded image: {image_path}")
                        else:
                            print(f"Image not found: {image_path}")
                            image_cache[image_path] = None
                    except pygame.error as e:
                        print(f"Error loading image {image_path}: {e}")
                        image_cache[image_path] = None
                if image:
                    screen.blit(image, (x, y))
                else:
                    pygame.draw.rect(screen, BLUE, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                    draw_text(screen, tpl["name"], x + 5, y + CARD_HEIGHT // 2, BLACK)
                pygame.draw.rect(screen, YELLOW, (x, y, CARD_WIDTH, CARD_HEIGHT), 2, border_radius=10)
                draw_text(screen, "Featured Card", x, y - 20, YELLOW)
                draw_text(screen, upgraded_tpl["name"], x + 5, y + 5, BLACK)
                draw_text(screen, f"PWR: {int(upgraded_tpl['power'])} (+{upgraded_tpl['power_boost']}%)", x + 5, y + 30, RED)
                draw_text(screen, f"RES: {int(upgraded_tpl['resistance'])} (+{upgraded_tpl['res_boost']}%)", x + 5, y + 55, BLUE)

        if player_data:
            if len(player_data["deck"]) < 5:
                notification = "Deck incomplete! Select 5 cards in Deck Select!"
                notification_timer = NOTIFICATION_DURATION
            elif any(player_data["upgrades"].get(str(cid), {}).get("count", 0) < MAX_UPGRADES for cid in player_data["inventory"]):
                notification = "Upgrade your cards in the Shop! use 15M"
                notification_timer = NOTIFICATION_DURATION
            else:
                notification = "Lead your ultimate deck to victory!"
                notification_timer = NOTIFICATION_DURATION
        else:
            notification = "Start your epic journey!"
            notification_timer = NOTIFICATION_DURATION
        if notification and notification_timer > 0 and show_text:
            alpha = int(255 * (notification_timer / NOTIFICATION_DURATION))
            text_surface = font.render(notification, True, YELLOW)
            text_surface.set_alpha(alpha)
            text_rect = text_surface.get_rect(center=(WIDTH // 2, HEIGHT - 50))
            screen.blit(text_surface, text_rect)
            notification_timer -= 1 / FPS
            if notification_timer <= 0:
                notification = ""

        mx, my = pygame.mouse.get_pos()
        for i, item in enumerate(menu_items):
            x = WIDTH // 2 - 50
            y = 150 + i * 50
            rect = pygame.Rect(x, y, 100, 40)
            is_hovered = rect.collidepoint(mx, my)
            color = YELLOW if i == selected else WHITE
            if is_hovered:
                pygame.draw.rect(screen, (10, 10, 10), (x + 5, y + 5, 110, 44), border_radius=10)
                screen.blit(hover_gradient, (x - 5, y - 2))
                shake_offset = math.sin(frame_count * 0.2) * 2
                x += shake_offset
            else:
                screen.blit(button_gradient, (x, y))
            pygame.draw.rect(screen, color, (x, y, 100, 40), 2, border_radius=10)
            draw_text(screen, item, x + 50, y + 20, BLACK, center=True)
            if is_hovered and random.random() < 0.2:
                screen.blit(particle_surface, (x + random.randint(0, 100), y + random.randint(0, 40)))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_player_data(player_data)
                cleanup_audio()
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    selected = (selected - 1) % len(menu_items)
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                elif event.key == pygame.K_DOWN:
                    selected = (selected + 1) % len(menu_items)
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                elif event.key == pygame.K_RETURN:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    if menu_items[selected] == "Start":
                        if player_data and len(player_data["deck"]) == 5:
                            main_menu(player_data)
                        elif player_data:
                            notification = "Deck incomplete! Select 5 cards in Deck Select!"
                            notification_timer = NOTIFICATION_DURATION
                        else:
                            notification = "No saved game! Start a new game."
                            notification_timer = NOTIFICATION_DURATION
                    elif menu_items[selected] == "New Game":
                        player_data = {
                            "money": 10_000_000,
                            "battle_count": 0,
                            "inventory": [],
                            "free_cards": random.sample(range(0, 100), 10),
                            "deck": [],
                            "upgrades": {}
                        }
                        save_player_data(player_data)
                        main_menu(player_data)
                    elif menu_items[selected] == "Settings":
                        notification = "Settings: Coming soon!"
                        notification_timer = NOTIFICATION_DURATION
                    elif menu_items[selected] == "Quit":
                        save_player_data(player_data)
                        cleanup_audio()
                        pygame.quit()
                        sys.exit()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                for i, item in enumerate(menu_items):
                    rect = pygame.Rect(WIDTH // 2 - 50, 150 + i * 50, 100, 40)
                    if rect.collidepoint(event.pos):
                        selected = i
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                        if menu_items[selected] == "Start":
                            if player_data and len(player_data["deck"]) == 5:
                                main_menu(player_data)
                            elif player_data:
                                notification = "Deck incomplete! Select 5 cards in Deck Select!"
                                notification_timer = NOTIFICATION_DURATION
                            else:
                                notification = "No saved game! Start a new game."
                                notification_timer = NOTIFICATION_DURATION
                        elif menu_items[selected] == "New Game":
                            player_data = {
                                "money": 10_000_000,
                                "battle_count": 0,
                                "inventory": [],
                                "free_cards": random.sample(range(0, 100), 10),
                                "deck": [],
                                "upgrades": {}
                            }
                            save_player_data(player_data)
                            main_menu(player_data)
                        elif menu_items[selected] == "Settings":
                            notification = "Settings: Coming soon!"
                            notification_timer = NOTIFICATION_DURATION
                        elif menu_items[selected] == "Quit":
                            save_player_data(player_data)
                            cleanup_audio()
                            pygame.quit()
                            sys.exit()

        pygame.display.flip()
        clock.tick(FPS)

# ==============================
#       START GAME SCREEN
# ==============================
def start_game_screen(player_data):
    """Screen for selecting game mode before starting battle with deck validation."""
    play_background_music("title")  # Reuse title music
    menu_items = ["Normal Mode", "Auto Mode", "Back"]
    selected = 0
    notification = ""
    notification_timer = 0
    NOTIFICATION_DURATION = 2.0

    gradient_surface = pygame.Surface((WIDTH, HEIGHT))
    for y in range(HEIGHT):
        r = 30 + (y / HEIGHT) * 20
        g = 30 + (y / HEIGHT) * 20
        b = 50 + (y / HEIGHT) * 30
        pygame.draw.line(gradient_surface, (r, g, b), (0, y), (WIDTH, y))

    while True:
        if start_background:
            screen.blit(start_background, (0, 0))
        else:
            screen.blit(gradient_surface, (0, 0))

        draw_text(screen, "Start Game", WIDTH // 2, 50, YELLOW, center=True, font=title_font)
        
        draw_text(screen, f"Money: ${player_data['money']:,}", 50, 150, YELLOW)
        draw_text(screen, f"Battles: {player_data['battle_count']}", 50, 180, WHITE)
        draw_text(screen, f"Deck: {len(player_data['deck'])}/5 cards", 50, 210, GREEN if len(player_data['deck']) == 5 else RED)
        
        deck_cards = create_cards_by_ids(player_data["deck"], HEIGHT - 200, start_x=50, spacing=110)
        for card in deck_cards:
            card.draw(screen)

        if len(player_data["deck"]) < 5:
            notification = "Deck incomplete! Select 5 cards in Deck Select!"
            notification_timer = NOTIFICATION_DURATION
        elif notification and notification_timer > 0:
            alpha = int(255 * (notification_timer / NOTIFICATION_DURATION))
            text_surface = font.render(notification, True, YELLOW)
            text_surface.set_alpha(alpha)
            text_rect = text_surface.get_rect(center=(WIDTH // 2, HEIGHT - 50))
            screen.blit(text_surface, text_rect)
            notification_timer -= 1 / FPS
            if notification_timer <= 0:
                notification = ""

        mx, my = pygame.mouse.get_pos()
        for i, item in enumerate(menu_items):
            x = WIDTH // 2 - 50
            y = 300 + i * 50
            rect = pygame.Rect(x, y, 100, 40)
            is_hovered = rect.collidepoint(mx, my)
            color = YELLOW if i == selected else WHITE
            can_select = len(player_data["deck"]) == 5 or item == "Back"
            button_color = GRAY if not can_select else (GREEN if is_hovered else WHITE)
            pygame.draw.rect(screen, (10, 10, 10), (x + 5, y + 5, 110, 44), border_radius=10)
            pygame.draw.rect(screen, button_color, (x, y, 100, 40), border_radius=10)
            pygame.draw.rect(screen, color, (x, y, 100, 40), 2, border_radius=10)
            draw_text(screen, item, x + 50, y + 20, BLACK, center=True)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_player_data(player_data)
                cleanup_audio()
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    selected = (selected - 1) % len(menu_items)
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                elif event.key == pygame.K_DOWN:
                    selected = (selected + 1) % len(menu_items)
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                elif event.key == pygame.K_RETURN:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    if menu_items[selected] == "Normal Mode" and len(player_data["deck"]) == 5:
                        game_loop(player_data, auto_play=False)
                    elif menu_items[selected] == "Auto Mode" and len(player_data["deck"]) == 5:
                        game_loop(player_data, auto_play=True)
                    elif menu_items[selected] == "Back":
                        return
                    else:
                        notification = "Deck incomplete! Select 5 cards in Deck Select!"
                        notification_timer = NOTIFICATION_DURATION
                elif event.key == pygame.K_ESCAPE:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    return
            elif event.type == pygame.MOUSEBUTTONDOWN:
                for i, item in enumerate(menu_items):
                    rect = pygame.Rect(WIDTH // 2 - 50, 300 + i * 50, 100, 40)
                    if rect.collidepoint(event.pos):
                        selected = i
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                        if menu_items[selected] == "Normal Mode" and len(player_data["deck"]) == 5:
                            game_loop(player_data, auto_play=False)
                        elif menu_items[selected] == "Auto Mode" and len(player_data["deck"]) == 5:
                            game_loop(player_data, auto_play=True)
                        elif menu_items[selected] == "Back":
                            return
                        else:
                            notification = "Deck incomplete! Select 5 cards in Deck Select!"
                            notification_timer = NOTIFICATION_DURATION

        pygame.display.flip()
        clock.tick(FPS)

# ==============================
#          GAME LOOP
# ==============================
def game_loop(player_data, auto_play=False):
    """Main game loop for the battle system with deck validation."""
    play_background_music("battle")  # Play battle music
    if len(player_data["deck"]) != 5:
        if battle_background:
            screen.blit(battle_background, (0, 0))
        else:
            screen.fill(BLACK)
        draw_text(screen, "Deck incomplete! Select 5 cards in Deck Select!", WIDTH // 2, HEIGHT // 2, RED, center=True)
        pygame.display.flip()
        pygame.time.wait(2000)
        return

    player_cards = create_cards_by_ids(player_data["deck"], HEIGHT - 200)
    if not player_cards:
        if battle_background:
            screen.blit(battle_background, (0, 0))
        else:
            screen.fill(BLACK)
        draw_text(screen, "Failed to initialize player cards!", WIDTH // 2, HEIGHT // 2, RED, center=True)
        pygame.display.flip()
        pygame.time.wait(2000)
        return

    enemy_ids = random.sample(range(100), 3)
    enemy_tpls = scale_enemy_cards(enemy_ids, player_data["battle_count"])
    enemy_cards = [Card(tpl, 50 + i * 150, 50) for i, tpl in enumerate(enemy_tpls)]

    for i, c in enumerate(player_cards):
        c.x = -150
        c.y = HEIGHT - 200
        c.base_x = c.x
        c.base_y = c.y
    for i, c in enumerate(enemy_cards):
        c.x = WIDTH + 150
        c.y = 50
        c.base_x = c.x
        c.base_y = c.y

    finished = False
    while not finished:
        if battle_background:
            screen.blit(battle_background, (0, 0))
        else:
            screen.fill(BLACK)
        finished = True
        for i, card in enumerate(player_cards):
            target_x = 50 + i * 150
            if card.x < target_x:
                card.x += 15
                card.base_x = card.x
                finished = False
            card.draw(screen)
        for i, card in enumerate(enemy_cards):
            target_x = 50 + i * 150
            if card.x > target_x:
                card.x -= 15
                card.base_x = card.x
                finished = False
            card.draw(screen)
        pygame.display.flip()
        clock.tick(FPS)

    turn = "player"
    selected_card = None
    winner = None
    player_data["battle_count"] += 1

    while True:
        if battle_background:
            screen.blit(battle_background, (0, 0))
        else:
            screen.fill(BLACK)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_player_data(player_data)
                cleanup_audio()
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and winner:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    print("Spacebar pressed, returning to Main Menu")
                    try:
                        save_player_data(player_data)
                    except Exception as e:
                        print(f"Error saving player data: {e}")
                    return
            if not auto_play and turn == "player" and event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                for card in player_cards:
                    if card.active and card.x < mx < card.x + CARD_WIDTH and card.y < my < card.y + CARD_HEIGHT:
                        selected_card = card
                        if sound_effects["card_select"]:
                            sound_effects["card_select"].play()
                        print(f"Selected card: {card.name}")

        if not winner:
            active_player_cards = [c for c in player_cards if c.active]
            active_enemy_cards = [c for c in enemy_cards if c.active]
            if not active_player_cards or not active_enemy_cards:
                winner = "Enemy" if not active_player_cards else "Player"
                print(f"Winner determined: {winner}")
                if winner == "Player":
                    player_data["money"] += 10_000_000
                    print("Player wins, added 10,000,000 money")
                    if sound_effects["victory"]:
                        sound_effects["victory"].play()
                else:
                    player_data["money"] = max(0, player_data["money"] - 500_000)
                    print("Enemy wins, deducted 500,000 money")
                    if sound_effects["defeat"]:
                        sound_effects["defeat"].play()
            elif turn == "player":
                if auto_play or selected_card:
                    if active_enemy_cards:
                        attacker = selected_card if selected_card else random.choice(active_player_cards)
                        target = random.choice(active_enemy_cards)
                        attacker.attack(target)
                        print(f"Player card {attacker.name} attacks {target.name}")
                    turn = "enemy"
                    selected_card = None
            else:
                if active_player_cards:
                    attacker = random.choice(active_enemy_cards)
                    target = random.choice(active_player_cards)
                    attacker.attack(target)
                    print(f"Enemy card {attacker.name} attacks {target.name}")
                turn = "player"

        for card in player_cards + enemy_cards:
            card.draw(screen)

        draw_text(screen, f"Money: ${player_data['money']:,}", WIDTH - 250, 10, YELLOW)
        draw_text(screen, f"Battle: {player_data['battle_count']}", 10, 10, WHITE)

        if winner:
            draw_text(screen, f"{winner} Wins! Press SPACE to Restart", WIDTH // 2, HEIGHT // 2, YELLOW, center=True)

        pygame.display.flip()
        clock.tick(FPS)

# ==============================
#          SHOP SCREEN
# ==============================
def shop_screen(player_data):
    """Screen for buying, selling, and upgrading cards with modern UI and enhanced UX."""
    play_background_music("shop")  # Play shop music
    selected_index = 0
    scroll_offset = 0
    per_page = 5
    shop_cards = card_templates
    mode = "buy"
    inventory_cards = player_data["inventory"] + player_data["free_cards"]
    selected_sell_index = 0
    sell_scroll_offset = 0
    selected_upgrade_index = 0
    upgrade_scroll_offset = 0
    filter_type = "all"
    compare_cards = []
    notification = ""
    notification_timer = 0
    NOTIFICATION_DURATION = 2.0

    gradient_surface = pygame.Surface((WIDTH, HEIGHT))
    for y in range(HEIGHT):
        r = 30 + (y / HEIGHT) * 20
        g = 30 + (y / HEIGHT) * 20
        b = 50 + (y / HEIGHT) * 30
        pygame.draw.line(gradient_surface, (r, g, b), (0, y), (WIDTH, y))

    while True:
        screen.blit(gradient_surface, (0, 0))
        
        draw_text(screen, f"Card Shop - {mode.capitalize()} Mode", WIDTH // 2, 20, YELLOW, center=True, font=title_font)
        draw_text(screen, f"Money: ${player_data['money']:,}", 10, 60, YELLOW)
        draw_text(screen, f"Inventory: {len(inventory_cards)} cards", 10, 90, WHITE)
        draw_text(screen, f"Deck: {len(player_data['deck'])}/5 cards", 10, 120, WHITE)
        draw_text(screen, "Press TAB to switch modes | SPACE to compare cards", WIDTH // 2, HEIGHT - 30, WHITE, center=True)

        filter_options = ["All", "Normal (0-99)", "Special (100-109)"]
        for i, f in enumerate(filter_options):
            color = GREEN if filter_type == f.lower() else WHITE
            rect = pygame.Rect(WIDTH - 150, 60 + i * 30, 120, 25)
            pygame.draw.rect(screen, color, rect, 2, border_radius=5)
            draw_text(screen, f, WIDTH - 140, 65 + i * 30, color)

        filtered_cards = shop_cards
        if filter_type == "normal (0-99)":
            filtered_cards = [c for c in shop_cards if 0 <= c["id"] <= 99]
        elif filter_type == "special (100-109)":
            filtered_cards = [c for c in shop_cards if 100 <= c["id"] <= 109]

        mx, my = pygame.mouse.get_pos()

        if mode == "buy":
            start_idx = scroll_offset
            end_idx = min(scroll_offset + per_page, len(filtered_cards))

            for i in range(start_idx, end_idx):
                ctpl = filtered_cards[i]
                upgraded_tpl = apply_upgrades(ctpl, player_data["upgrades"])
                x = 50 + (i - start_idx) * 160
                y = 150
                color = YELLOW if i == selected_index else WHITE if ctpl["id"] not in inventory_cards else GRAY

                pygame.draw.rect(screen, (10, 10, 10), (x + 5, y + 5, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                image_path = os.path.join(IMAGE_DIR, f"{ctpl['name']}.png")
                image = image_cache.get(image_path)
                if image is None and image_path not in image_cache:
                    try:
                        if os.path.exists(image_path):
                            image = pygame.image.load(image_path)
                            image = pygame.transform.scale(image, (CARD_WIDTH, CARD_HEIGHT))
                            image_cache[image_path] = image
                            print(f"Loaded image: {image_path}")
                        else:
                            print(f"Image not found: {image_path}")
                            image_cache[image_path] = None
                    except pygame.error as e:
                        print(f"Error loading image {image_path}: {e}")
                        image_cache[image_path] = None

                if image:
                    screen.blit(image, (x, y))
                else:
                    pygame.draw.rect(screen, WHITE, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                    fang_points = [(x + 10, y + 10), (x + 15, y + 25), (x + 20, y + 10), (x + 25, y + 25), (x + 30, y + 10)]
                    pygame.draw.lines(screen, (200, 0, 0), False, fang_points, 3)
                pygame.draw.rect(screen, color, (x, y, CARD_WIDTH, CARD_HEIGHT), 2, border_radius=10)

                draw_text(screen, upgraded_tpl["name"], x + 5, y + 5, BLACK)
                draw_text(screen, f"PWR: {int(upgraded_tpl['power'])} (+{upgraded_tpl['power_boost']}%)", x + 5, y + 30, RED)
                draw_text(screen, f"RES: {int(upgraded_tpl['resistance'])} (+{upgraded_tpl['res_boost']}%)", x + 5, y + 55, BLUE)
                price_color = GREEN if upgraded_tpl['price'] <= player_data["money"] else RED
                draw_text(screen, f"${upgraded_tpl['price']:,}", x + 5, y + CARD_HEIGHT - 30, price_color)
                if ctpl["id"] in inventory_cards:
                    draw_text(screen, "Owned", x + 5, y + CARD_HEIGHT - 50, YELLOW)

            buy_rect = pygame.Rect(WIDTH // 2 - 50, HEIGHT - 80, 100, 40)
            can_buy = player_data["money"] >= filtered_cards[selected_index]["price"] and filtered_cards[selected_index]["id"] not in inventory_cards
            pygame.draw.rect(screen, GREEN if can_buy else RED, buy_rect, border_radius=10)
            draw_text(screen, "Buy Card", buy_rect.centerx, buy_rect.centery, BLACK, center=True)

        elif mode == "sell":
            start_idx = sell_scroll_offset
            end_idx = min(sell_scroll_offset + per_page, len(inventory_cards))

            for i in range(start_idx, end_idx):
                cid = inventory_cards[i]
                ctpl = next((c for c in card_templates if c["id"] == cid), None)
                if ctpl:
                    upgraded_tpl = apply_upgrades(ctpl, player_data["upgrades"])
                    x = 50 + (i - start_idx) * 160
                    y = 150
                    color = YELLOW if i == selected_sell_index else WHITE

                    pygame.draw.rect(screen, (10, 10, 10), (x + 5, y + 5, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                    image_path = os.path.join(IMAGE_DIR, f"{ctpl['name']}.png")
                    image = image_cache.get(image_path)
                    if image is None and image_path not in image_cache:
                        try:
                            if os.path.exists(image_path):
                                image = pygame.image.load(image_path)
                                image = pygame.transform.scale(image, (CARD_WIDTH, CARD_HEIGHT))
                                image_cache[image_path] = image
                                print(f"Loaded image: {image_path}")
                            else:
                                print(f"Image not found: {image_path}")
                                image_cache[image_path] = None
                        except pygame.error as e:
                            print(f"Error loading image {image_path}: {e}")
                            image_cache[image_path] = None

                    if image:
                        screen.blit(image, (x, y))
                    else:
                        pygame.draw.rect(screen, WHITE, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                        fang_points = [(x + 10, y + 10), (x + 15, y + 25), (x + 20, y + 10), (x + 25, y + 25), (x + 30, y + 10)]
                        pygame.draw.lines(screen, (200, 0, 0), False, fang_points, 3)
                    pygame.draw.rect(screen, color, (x, y, CARD_WIDTH, CARD_HEIGHT), 2, border_radius=10)

                    draw_text(screen, upgraded_tpl["name"], x + 5, y + 5, BLACK)
                    draw_text(screen, f"PWR: {int(upgraded_tpl['power'])} (+{upgraded_tpl['power_boost']}%)", x + 5, y + 30, RED)
                    draw_text(screen, f"RES: {int(upgraded_tpl['resistance'])} (+{upgraded_tpl['res_boost']}%)", x + 5, y + 55, BLUE)
                    sell_price = ctpl["price"] // 2 if ctpl["price"] > 0 else 0
                    draw_text(screen, f"Sell: ${sell_price:,}", x + 5, y + CARD_HEIGHT - 30, YELLOW)

            sell_rect = pygame.Rect(WIDTH // 2 - 50, HEIGHT - 80, 100, 40)
            can_sell = len(inventory_cards) > 1
            pygame.draw.rect(screen, YELLOW if can_sell else GRAY, sell_rect, border_radius=10)
            draw_text(screen, "Sell Card", sell_rect.centerx, sell_rect.centery, BLACK, center=True)

        elif mode == "upgrade":
            start_idx = upgrade_scroll_offset
            end_idx = min(upgrade_scroll_offset + per_page, len(inventory_cards))

            for i in range(start_idx, end_idx):
                cid = inventory_cards[i]
                ctpl = next((c for c in card_templates if c["id"] == cid), None)
                if ctpl:
                    upgraded_tpl = apply_upgrades(ctpl, player_data["upgrades"])
                    x = 50 + (i - start_idx) * 160
                    y = 150
                    color = YELLOW if i == selected_upgrade_index else WHITE

                    pygame.draw.rect(screen, (10, 10, 10), (x + 5, y + 5, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                    image_path = os.path.join(IMAGE_DIR, f"{ctpl['name']}.png")
                    image = image_cache.get(image_path)
                    if image is None and image_path not in image_cache:
                        try:
                            if os.path.exists(image_path):
                                image = pygame.image.load(image_path)
                                image = pygame.transform.scale(image, (CARD_WIDTH, CARD_HEIGHT))
                                image_cache[image_path] = image
                                print(f"Loaded image: {image_path}")
                            else:
                                print(f"Image not found: {image_path}")
                                image_cache[image_path] = None
                        except pygame.error as e:
                            print(f"Error loading image {image_path}: {e}")
                            image_cache[image_path] = None

                    if image:
                        screen.blit(image, (x, y))
                    else:
                        pygame.draw.rect(screen, WHITE, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                        fang_points = [(x + 10, y + 10), (x + 15, y + 25), (x + 20, y + 10), (x + 25, y + 25), (x + 30, y + 10)]
                        pygame.draw.lines(screen, (200, 0, 0), False, fang_points, 3)
                    pygame.draw.rect(screen, color, (x, y, CARD_WIDTH, CARD_HEIGHT), 2, border_radius=10)

                    draw_text(screen, upgraded_tpl["name"], x + 5, y + 5, BLACK)
                    draw_text(screen, f"PWR: {int(upgraded_tpl['power'])} (+{upgraded_tpl['power_boost']}%)", x + 5, y + 30, RED)
                    draw_text(screen, f"RES: {int(upgraded_tpl['resistance'])} (+{upgraded_tpl['res_boost']}%)", x + 5, y + 55, BLUE)
                    upgrade_count = player_data["upgrades"].get(str(cid), {}).get("count", 0)
                    draw_text(screen, f"Upgrades: {upgrade_count}/{MAX_UPGRADES}", x + 5, y + CARD_HEIGHT - 30, YELLOW)

            upgrade_rect = pygame.Rect(WIDTH // 2 - 50, HEIGHT - 80, 100, 40)
            can_upgrade = len(inventory_cards) > 0 and player_data["money"] >= UPGRADE_COST
            if can_upgrade and inventory_cards:
                cid = inventory_cards[selected_upgrade_index]
                upgrade_count = player_data["upgrades"].get(str(cid), {}).get("count", 0)
                can_upgrade = can_upgrade and upgrade_count < MAX_UPGRADES
            pygame.draw.rect(screen, GREEN if can_upgrade else RED, upgrade_rect, border_radius=10)
            draw_text(screen, "Upgrade", upgrade_rect.centerx, upgrade_rect.centery, BLACK, center=True)

        compare_rect = pygame.Rect(WIDTH // 2 + 70, HEIGHT - 80, 100, 40)
        pygame.draw.rect(screen, BLUE if compare_cards else GRAY, compare_rect, border_radius=10)
        draw_text(screen, "Compare", compare_rect.centerx, compare_rect.centery, BLACK, center=True)

        if notification and notification_timer > 0:
            draw_text(screen, notification, WIDTH // 2, HEIGHT - 120, YELLOW, center=True)
            notification_timer -= 1 / FPS
            if notification_timer <= 0:
                notification = ""

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_player_data(player_data)
                cleanup_audio()
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_TAB:
                    mode = {"buy": "sell", "sell": "upgrade", "upgrade": "buy"}[mode]
                    compare_cards = []
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                elif event.key == pygame.K_SPACE and mode == "buy" and len(compare_cards) < 2:
                    if filtered_cards[selected_index]["id"] not in compare_cards:
                        compare_cards.append(filtered_cards[selected_index]["id"])
                        notification = f"Added {filtered_cards[selected_index]['name']} to compare"
                        notification_timer = NOTIFICATION_DURATION
                        if sound_effects["card_select"]:
                            sound_effects["card_select"].play()
                elif event.key == pygame.K_LEFT:
                    if mode == "buy" and selected_index > 0:
                        selected_index -= 1
                        if selected_index < scroll_offset:
                            scroll_offset -= 1
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                    elif mode == "sell" and selected_sell_index > 0:
                        selected_sell_index -= 1
                        if selected_sell_index < sell_scroll_offset:
                            sell_scroll_offset -= 1
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                    elif mode == "upgrade" and selected_upgrade_index > 0:
                        selected_upgrade_index -= 1
                        if selected_upgrade_index < upgrade_scroll_offset:
                            upgrade_scroll_offset -= 1
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                elif event.key == pygame.K_RIGHT:
                    if mode == "buy" and selected_index < len(filtered_cards) - 1:
                        selected_index += 1
                        if selected_index >= scroll_offset + per_page:
                            scroll_offset += 1
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                    elif mode == "sell" and selected_sell_index < len(inventory_cards) - 1:
                        selected_sell_index += 1
                        if selected_sell_index >= sell_scroll_offset + per_page:
                            sell_scroll_offset += 1
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                    elif mode == "upgrade" and selected_upgrade_index < len(inventory_cards) - 1:
                        selected_upgrade_index += 1
                        if selected_upgrade_index >= upgrade_scroll_offset + per_page:
                            upgrade_scroll_offset += 1
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                elif event.key == pygame.K_ESCAPE:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    save_player_data(player_data)
                    return
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if mode == "buy" and buy_rect.collidepoint(event.pos):
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    card_to_buy = filtered_cards[selected_index]
                    if player_data["money"] >= card_to_buy["price"] and card_to_buy["id"] not in inventory_cards:
                        player_data["money"] -= card_to_buy["price"]
                        player_data["inventory"].append(card_to_buy["id"])
                        inventory_cards = player_data["inventory"] + player_data["free_cards"]
                        notification = f"Bought {card_to_buy['name']}!"
                        notification_timer = NOTIFICATION_DURATION
                        save_player_data(player_data)
                    elif card_to_buy["id"] in inventory_cards:
                        notification = "Card already owned!"
                        notification_timer = NOTIFICATION_DURATION
                    else:
                        notification = "Not enough money!"
                        notification_timer = NOTIFICATION_DURATION
                elif mode == "sell" and sell_rect.collidepoint(event.pos) and inventory_cards and len(inventory_cards) > 1:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    card_to_sell = inventory_cards[selected_sell_index]
                    ctpl = next((c for c in card_templates if c["id"] == card_to_sell), None)
                    if ctpl:
                        sell_price = ctpl["price"] // 2 if ctpl["price"] > 0 else 0
                        player_data["money"] += sell_price
                        if card_to_sell in player_data["inventory"]:
                            player_data["inventory"].remove(card_to_sell)
                        elif card_to_sell in player_data["free_cards"]:
                            player_data["free_cards"].remove(card_to_sell)
                        if card_to_sell in player_data["deck"]:
                            player_data["deck"].remove(card_to_sell)
                        inventory_cards = player_data["inventory"] + player_data["free_cards"]
                        if selected_sell_index >= len(inventory_cards):
                            selected_sell_index = max(0, len(inventory_cards) - 1)
                            sell_scroll_offset = max(0, selected_sell_index - per_page + 1)
                        notification = f"Sold {ctpl['name']} for ${sell_price:,}!"
                        notification_timer = NOTIFICATION_DURATION
                        save_player_data(player_data)
                elif mode == "upgrade" and upgrade_rect.collidepoint(event.pos) and inventory_cards:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    cid = inventory_cards[selected_upgrade_index]
                    upgrade_count = player_data["upgrades"].get(str(cid), {}).get("count", 0)
                    if player_data["money"] >= UPGRADE_COST and upgrade_count < MAX_UPGRADES:
                        player_data["money"] -= UPGRADE_COST
                        power_boost = random.randint(10, 80)
                        res_boost = random.randint(10, 80)
                        player_data["upgrades"][str(cid)] = player_data["upgrades"].get(str(cid), {})
                        player_data["upgrades"][str(cid)]["power_boost"] = player_data["upgrades"][str(cid)].get("power_boost", 0) + power_boost
                        player_data["upgrades"][str(cid)]["res_boost"] = player_data["upgrades"][str(cid)].get("res_boost", 0) + res_boost
                        player_data["upgrades"][str(cid)]["count"] = upgrade_count + 1
                        notification = f"Upgraded {next(c['name'] for c in card_templates if c['id'] == cid)}! +{power_boost}% PWR, +{res_boost}% RES"
                        notification_timer = NOTIFICATION_DURATION
                        save_player_data(player_data)
                    elif upgrade_count >= MAX_UPGRADES:
                        notification = "Max upgrades reached!"
                        notification_timer = NOTIFICATION_DURATION
                    else:
                        notification = "Not enough money for upgrade!"
                        notification_timer = NOTIFICATION_DURATION
                elif compare_rect.collidepoint(event.pos) and compare_cards:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    screen.fill(DARKGRAY)
                    draw_text(screen, "Card Comparison", WIDTH // 2, 20, YELLOW, center=True, font=title_font)
                    for i, cid in enumerate(compare_cards):
                        ctpl = next((c for c in card_templates if c["id"] == cid), None)
                        if ctpl:
                            upgraded_tpl = apply_upgrades(ctpl, player_data["upgrades"])
                            x = WIDTH // 2 - 100 + i * 200
                            y = 100
                            image_path = os.path.join(IMAGE_DIR, f"{ctpl['name']}.png")
                            image = image_cache.get(image_path)
                            if image is None and image_path not in image_cache:
                                try:
                                    if os.path.exists(image_path):
                                        image = pygame.image.load(image_path)
                                        image = pygame.transform.scale(image, (CARD_WIDTH, CARD_HEIGHT))
                                        image_cache[image_path] = image
                                        print(f"Loaded image: {image_path}")
                                    else:
                                        print(f"Image not found: {image_path}")
                                        image_cache[image_path] = None
                                except pygame.error as e:
                                    print(f"Error loading image {image_path}: {e}")
                                    image_cache[image_path] = None

                            if image:
                                screen.blit(image, (x, y))
                            else:
                                pygame.draw.rect(screen, WHITE, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                                fang_points = [(x + 10, y + 10), (x + 15, y + 25), (x + 20, y + 10), (x + 25, y + 25), (x + 30, y + 10)]
                                pygame.draw.lines(screen, (200, 0, 0), False, fang_points, 3)
                            pygame.draw.rect(screen, WHITE, (x, y, CARD_WIDTH, CARD_HEIGHT), 2, border_radius=10)

                            draw_text(screen, upgraded_tpl["name"], x + 5, y + 5, BLACK)
                            draw_text(screen, f"PWR: {int(upgraded_tpl['power'])} (+{upgraded_tpl['power_boost']}%)", x + 5, y + 30, RED)
                            draw_text(screen, f"RES: {int(upgraded_tpl['resistance'])} (+{upgraded_tpl['res_boost']}%)", x + 5, y + 55, BLUE)
                            draw_text(screen, f"${upgraded_tpl['price']:,}", x + 5, y + CARD_HEIGHT - 30, YELLOW)
                    draw_text(screen, "Press ESC to return", WIDTH // 2, HEIGHT - 50, WHITE, center=True)
                    pygame.display.flip()
                    while True:
                        for sub_event in pygame.event.get():
                            if sub_event.type == pygame.KEYDOWN and sub_event.key == pygame.K_ESCAPE:
                                if sound_effects["menu_click"]:
                                    sound_effects["menu_click"].play()
                                compare_cards = []
                                break
                        else:
                            continue
                        break
                for i, f in enumerate(filter_options):
                    rect = pygame.Rect(WIDTH - 150, 60 + i * 30, 120, 25)
                    if rect.collidepoint(event.pos):
                        filter_type = f.lower()
                        selected_index = 0
                        scroll_offset = 0
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()

        pygame.display.flip()
        clock.tick(FPS)

# ==============================
#       DECK SELECT SCREEN
# ==============================
def deck_select_screen(player_data):
    """Screen for selecting cards for the player's deck with modern UI and clear selection areas."""
    play_background_music("deck_select")  # Play deck select music
    selected_index = 0
    deck = player_data["deck"][:]
    inventory = player_data["inventory"] + player_data["free_cards"]
    notification = ""
    notification_timer = 0
    NOTIFICATION_DURATION = 2.0
    filter_type = "all"
    sort_type = "id"

    gradient_surface = pygame.Surface((WIDTH, HEIGHT))
    for y in range(HEIGHT):
        r = 30 + (y / HEIGHT) * 20
        g = 30 + (y / HEIGHT) * 20
        b = 50 + (y / HEIGHT) * 30
        pygame.draw.line(gradient_surface, (r, g, b), (0, y), (WIDTH, y))

    while True:
        screen.blit(gradient_surface, (0, 0))

        draw_text(screen, "Deck Select - Choose up to 5 Cards", WIDTH // 2, 20, YELLOW, center=True, font=title_font)
        draw_text(screen, f"Money: ${player_data['money']:,}", 10, 60, YELLOW)
        draw_text(screen, f"Inventory: {len(inventory)} cards", 10, 90, WHITE)
        draw_text(screen, f"Deck: {len(deck)}/5 cards", 10, 120, GREEN if len(deck) == 5 else RED)
        draw_text(screen, "Press SPACE to save | C to clear | F to filter | S to sort", WIDTH // 2, HEIGHT - 30, WHITE, center=True)

        filter_options = ["All", "Special (100-109)"]
        for i, f in enumerate(filter_options):
            color = GREEN if filter_type == f.lower() else WHITE
            rect = pygame.Rect(WIDTH - 150, 60 + i * 30, 120, 25)
            pygame.draw.rect(screen, color, rect, 2, border_radius=5)
            draw_text(screen, f, WIDTH - 140, 65 + i * 30, color)

        sort_options = ["ID", "Power", "Resistance"]
        for i, s in enumerate(sort_options):
            color = GREEN if sort_type == s.lower() else WHITE
            rect = pygame.Rect(WIDTH - 150, 120 + i * 30, 120, 25)
            pygame.draw.rect(screen, color, rect, 2, border_radius=5)
            draw_text(screen, s, WIDTH - 140, 125 + i * 30, color)

        filtered_inventory = inventory
        if filter_type == "special (100-109)":
            filtered_inventory = [cid for cid in inventory if 100 <= cid <= 109]
        
        if sort_type == "power":
            filtered_inventory = sorted(filtered_inventory, key=lambda cid: apply_upgrades(next(c for c in card_templates if c["id"] == cid), player_data["upgrades"])["power"], reverse=True)
        elif sort_type == "resistance":
            filtered_inventory = sorted(filtered_inventory, key=lambda cid: apply_upgrades(next(c for c in card_templates if c["id"] == cid), player_data["upgrades"])["resistance"], reverse=True)

        mx, my = pygame.mouse.get_pos()

        pygame.draw.rect(screen, GREEN, (30, HEIGHT - CARD_HEIGHT - 80, WIDTH - 60, CARD_HEIGHT + 50), 2, border_radius=10)
        draw_text(screen, "Deck Area", 40, HEIGHT - CARD_HEIGHT - 70, GREEN)
        for i, cid in enumerate(deck):
            tpl = next((c for c in card_templates if c["id"] == cid), None)
            if tpl:
                upgraded_tpl = apply_upgrades(tpl, player_data["upgrades"])
                x = 50 + i * 110
                y = HEIGHT - CARD_HEIGHT - 60
                pygame.draw.rect(screen, (10, 10, 10), (x + 5, y + 5, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                image_path = os.path.join(IMAGE_DIR, f"{tpl['name']}.png")
                image = image_cache.get(image_path)
                if image is None and image_path not in image_cache:
                    try:
                        if os.path.exists(image_path):
                            image = pygame.image.load(image_path)
                            image = pygame.transform.scale(image, (CARD_WIDTH, CARD_HEIGHT))
                            image_cache[image_path] = image
                            print(f"Loaded image: {image_path}")
                        else:
                            print(f"Image not found: {image_path}")
                            image_cache[image_path] = None
                    except pygame.error as e:
                        print(f"Error loading image {image_path}: {e}")
                        image_cache[image_path] = None

                if image:
                    screen.blit(image, (x, y))
                else:
                    pygame.draw.rect(screen, BLUE if cid >= 100 else WHITE, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                    draw_text(screen, tpl["name"], x + 5, y + CARD_HEIGHT // 2, BLACK)
                pygame.draw.rect(screen, GREEN, (x, y, CARD_WIDTH, CARD_HEIGHT), 2, border_radius=10)

                draw_text(screen, upgraded_tpl["name"], x + 5, y + 5, BLACK)
                draw_text(screen, f"PWR: {int(upgraded_tpl['power'])}", x + 5, y + 30, RED)
                draw_text(screen, f"RES: {int(upgraded_tpl['resistance'])}", x + 5, y + 55, BLUE)

        pygame.draw.rect(screen, WHITE, (30, 150, WIDTH - 60, 350), 2, border_radius=10)
        draw_text(screen, "Inventory Area", 40, 160, WHITE)
        for i, cid in enumerate(filtered_inventory):
            tpl = next((c for c in card_templates if c["id"] == cid), None)
            if tpl:
                upgraded_tpl = apply_upgrades(tpl, player_data["upgrades"])
                x = 50 + (i % 7) * 110
                y = 200 + (i // 7) * 170
                color = YELLOW if i == selected_index else GREEN if cid in deck else WHITE
                pygame.draw.rect(screen, (10, 10, 10), (x + 5, y + 5, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                image_path = os.path.join(IMAGE_DIR, f"{tpl['name']}.png")
                image = image_cache.get(image_path)
                if image is None and image_path not in image_cache:
                    try:
                        if os.path.exists(image_path):
                            image = pygame.image.load(image_path)
                            image = pygame.transform.scale(image, (CARD_WIDTH, CARD_HEIGHT))
                            image_cache[image_path] = image
                            print(f"Loaded image: {image_path}")
                        else:
                            print(f"Image not found: {image_path}")
                            image_cache[image_path] = None
                    except pygame.error as e:
                        print(f"Error loading image {image_path}: {e}")
                        image_cache[image_path] = None

                if image:
                    screen.blit(image, (x, y))
                else:
                    pygame.draw.rect(screen, BLUE if cid >= 100 else WHITE, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=10)
                    draw_text(screen, tpl["name"], x + 5, y + CARD_HEIGHT // 2, BLACK)
                pygame.draw.rect(screen, color, (x, y, CARD_WIDTH, CARD_HEIGHT), 2, border_radius=10)

                draw_text(screen, upgraded_tpl["name"], x + 5, y + 5, BLACK)
                draw_text(screen, f"PWR: {int(upgraded_tpl['power'])}", x + 5, y + 30, RED)
                draw_text(screen, f"RES: {int(upgraded_tpl['resistance'])}", x + 5, y + 55, BLUE)

        confirm_rect = pygame.Rect(WIDTH // 2 - 110, HEIGHT - 80, 100, 40)
        pygame.draw.rect(screen, GREEN if len(deck) == 5 else YELLOW, confirm_rect, border_radius=10)
        draw_text(screen, "Confirm Deck", confirm_rect.centerx, confirm_rect.centery, BLACK, center=True)

        clear_rect = pygame.Rect(WIDTH // 2 + 10, HEIGHT - 80, 100, 40)
        pygame.draw.rect(screen, RED, clear_rect, border_radius=10)
        draw_text(screen, "Clear Deck", clear_rect.centerx, clear_rect.centery, BLACK, center=True)

        if notification and notification_timer > 0:
            draw_text(screen, notification, WIDTH // 2, HEIGHT - 120, YELLOW, center=True)
            notification_timer -= 1 / FPS
            if notification_timer <= 0:
                notification = ""

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_player_data(player_data)
                cleanup_audio()
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    if len(deck) < 5:
                        notification = f"Deck incomplete! {len(deck)}/5 cards selected"
                        notification_timer = NOTIFICATION_DURATION
                    else:
                        player_data["deck"] = deck
                        save_player_data(player_data)
                        notification = "Deck saved!"
                        notification_timer = NOTIFICATION_DURATION
                        return
                elif event.key == pygame.K_c:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    deck = []
                    notification = "Deck cleared!"
                    notification_timer = NOTIFICATION_DURATION
                elif event.key == pygame.K_f:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    filter_type = filter_options[(filter_options.index(filter_type) + 1) % len(filter_options)].lower()
                    selected_index = 0
                elif event.key == pygame.K_s:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play
                elif event.key == pygame.K_s:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    sort_type = sort_options[(sort_options.index(sort_type) + 1) % len(sort_options)].lower()
                    selected_index = 0
                elif event.key == pygame.K_LEFT:
                    if selected_index > 0:
                        selected_index -= 1
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                elif event.key == pygame.K_RIGHT:
                    if selected_index < len(filtered_inventory) - 1:
                        selected_index += 1
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                elif event.key == pygame.K_UP:
                    if selected_index >= 7:
                        selected_index -= 7
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                elif event.key == pygame.K_DOWN:
                    if selected_index + 7 < len(filtered_inventory):
                        selected_index += 7
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                elif event.key == pygame.K_RETURN:
                    if filtered_inventory and selected_index < len(filtered_inventory):
                        cid = filtered_inventory[selected_index]
                        if cid not in deck and len(deck) < 5:
                            deck.append(cid)
                            notification = f"Added {next(c['name'] for c in card_templates if c['id'] == cid)} to deck"
                            notification_timer = NOTIFICATION_DURATION
                            if sound_effects["card_select"]:
                                sound_effects["card_select"].play()
                        elif cid in deck:
                            deck.remove(cid)
                            notification = f"Removed {next(c['name'] for c in card_templates if c['id'] == cid)} from deck"
                            notification_timer = NOTIFICATION_DURATION
                            if sound_effects["card_select"]:
                                sound_effects["card_select"].play()
                        elif len(deck) >= 5:
                            notification = "Deck full! Remove a card to add another"
                            notification_timer = NOTIFICATION_DURATION
                            if sound_effects["menu_click"]:
                                sound_effects["menu_click"].play()
                elif event.key == pygame.K_ESCAPE:
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    return
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, cid in enumerate(filtered_inventory):
                    x = 50 + (i % 7) * 110
                    y = 200 + (i // 7) * 170
                    rect = pygame.Rect(x, y, CARD_WIDTH, CARD_HEIGHT)
                    if rect.collidepoint(event.pos):
                        selected_index = i
                        if cid not in deck and len(deck) < 5:
                            deck.append(cid)
                            notification = f"Added {next(c['name'] for c in card_templates if c['id'] == cid)} to deck"
                            notification_timer = NOTIFICATION_DURATION
                            if sound_effects["card_select"]:
                                sound_effects["card_select"].play()
                        elif cid in deck:
                            deck.remove(cid)
                            notification = f"Removed {next(c['name'] for c in card_templates if c['id'] == cid)} from deck"
                            notification_timer = NOTIFICATION_DURATION
                            if sound_effects["card_select"]:
                                sound_effects["card_select"].play()
                        elif len(deck) >= 5:
                            notification = "Deck full! Remove a card to add another"
                            notification_timer = NOTIFICATION_DURATION
                            if sound_effects["menu_click"]:
                                sound_effects["menu_click"].play()
                if confirm_rect.collidepoint(event.pos):
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    if len(deck) < 5:
                        notification = f"Deck incomplete! {len(deck)}/5 cards selected"
                        notification_timer = NOTIFICATION_DURATION
                    else:
                        player_data["deck"] = deck
                        save_player_data(player_data)
                        notification = "Deck saved!"
                        notification_timer = NOTIFICATION_DURATION
                        return
                if clear_rect.collidepoint(event.pos):
                    if sound_effects["menu_click"]:
                        sound_effects["menu_click"].play()
                    deck = []
                    notification = "Deck cleared!"
                    notification_timer = NOTIFICATION_DURATION
                for i, f in enumerate(filter_options):
                    rect = pygame.Rect(WIDTH - 150, 60 + i * 30, 120, 25)
                    if rect.collidepoint(event.pos):
                        filter_type = f.lower()
                        selected_index = 0
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()
                for i, s in enumerate(sort_options):
                    rect = pygame.Rect(WIDTH - 150, 120 + i * 30, 120, 25)
                    if rect.collidepoint(event.pos):
                        sort_type = s.lower()
                        selected_index = 0
                        if sound_effects["menu_click"]:
                            sound_effects["menu_click"].play()

        pygame.display.flip()
        clock.tick(FPS)

# ==============================
#         MAIN MENU
# ==============================
def main_menu(player_data):
    """Main menu screen with modern UI, animations, and engaging features."""
    menu_items = ["Start Battle", "Shop", "Deck Select", "Quick Battle", "Quit"]
    selected = 0
    notification = ""  # Notification message
    notification_timer = 0
    NOTIFICATION_DURATION = 2.0  # Seconds to show notification

    # Load sample cards from deck for animation
    sample_card_ids = player_data["deck"] if player_data["deck"] else [100]  # Fallback to Special 1 if deck is empty
    sample_cards = create_cards_by_ids(sample_card_ids, HEIGHT // 2, start_x=WIDTH + 150, spacing=150)
    for card in sample_cards:
        card.x = WIDTH + 150
        card.base_x = card.x

    # Gradient background
    gradient_surface = pygame.Surface((WIDTH, HEIGHT))
    for y in range(HEIGHT):
        r = 30 + (y / HEIGHT) * 20
        g = 30 + (y / HEIGHT) * 20
        b = 50 + (y / HEIGHT) * 30
        pygame.draw.line(gradient_surface, (r, g, b), (0, y), (WIDTH, y))

    # Button gradient
    button_gradient = pygame.Surface((100, 40))
    for y in range(40):
        r = 50 + (y / 40) * 100
        g = 100 + (y / 40) * 100
        b = 50
        pygame.draw.line(button_gradient, (r, g, b), (0, y), (100, y))

    # Hover button gradient (larger size)
    hover_gradient = pygame.Surface((110, 44))
    for y in range(44):
        r = 70 + (y / 44) * 120
        g = 120 + (y / 44) * 120
        b = 70
        pygame.draw.line(hover_gradient, (r, g, b), (0, y), (110, y))

    while True:
        # Draw background
        if start_background:
            screen.blit(start_background, (0, 0))
        else:
            screen.blit(gradient_surface, (0, 0))

        # Draw animated cards
        for i, card in enumerate(sample_cards):
            target_x = 50 + i * 150
            if card.x > target_x:
                card.x -= 10
                card.base_x = card.x
            elif card.x < -150:
                card.x = WIDTH + 150
                card.base_x = card.x
            card.draw(screen)

        # Draw title
        draw_text(screen, "Card Battle RPG", WIDTH // 2, 50, YELLOW, center=True, font=title_font)

        # Draw player info
        draw_text(screen, f"Money: ${player_data['money']:,}", 10, 60, YELLOW)
        draw_text(screen, f"Battles: {player_data['battle_count']}", 10, 90, WHITE)
        draw_text(screen, f"Deck: {len(player_data['deck'])}/5 cards", 10, 120, GREEN if len(player_data['deck']) == 5 else RED)

        # Draw notification or recommendation
        if len(player_data["deck"]) < 5:
            notification = "Add cards to your deck in Deck Select!"
            notification_timer = NOTIFICATION_DURATION
        elif any(player_data["upgrades"].get(str(cid), {}).get("count", 0) < MAX_UPGRADES for cid in player_data["inventory"]):
            notification = "Upgrade your cards in the Shop!"
            notification_timer = NOTIFICATION_DURATION
        else:
            notification = "Your deck is ready! Start a battle!"
            notification_timer = NOTIFICATION_DURATION
        if notification and notification_timer > 0:
            draw_text(screen, notification, WIDTH // 2, HEIGHT - 50, YELLOW, center=True)
            notification_timer -= 1 / FPS
            if notification_timer <= 0:
                notification = ""

        # Draw menu items with gradient buttons and hover effect
        mx, my = pygame.mouse.get_pos()
        for i, item in enumerate(menu_items):
            x = WIDTH // 2 - 50
            y = 150 + i * 50
            rect = pygame.Rect(x, y, 100, 40)
            is_hovered = rect.collidepoint(mx, my)
            color = YELLOW if i == selected else WHITE
            if is_hovered:
                pygame.draw.rect(screen, (10, 10, 10), (x + 5, y + 5, 110, 44), border_radius=10)  # Shadow
                screen.blit(hover_gradient, (x - 5, y - 2))
            else:
                screen.blit(button_gradient, (x, y))
            pygame.draw.rect(screen, color, (x, y, 100, 40), 2, border_radius=10)
            draw_text(screen, item, x + 50, y + 20, BLACK, center=True)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_player_data(player_data)
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    selected = (selected - 1) % len(menu_items)
                elif event.key == pygame.K_DOWN:
                    selected = (selected + 1) % len(menu_items)
                elif event.key == pygame.K_RETURN:
                    if menu_items[selected] == "Start Battle":
                        start_game_screen(player_data)
                    elif menu_items[selected] == "Shop":
                        shop_screen(player_data)
                    elif menu_items[selected] == "Deck Select":
                        deck_select_screen(player_data)
                    elif menu_items[selected] == "Quick Battle":
                        if len(player_data["deck"]) < 5:
                            notification = "Deck incomplete! Select 5 cards first!"
                            notification_timer = NOTIFICATION_DURATION
                        else:
                            game_loop(player_data, auto_play=False)  # Pass player_data
                    elif menu_items[selected] == "Quit":
                        save_player_data(player_data)
                        pygame.quit()
                        sys.exit()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                for i, item in enumerate(menu_items):
                    rect = pygame.Rect(WIDTH // 2 - 50, 150 + i * 50, 100, 40)
                    if rect.collidepoint(event.pos):
                        selected = i
                        if menu_items[selected] == "Start Battle":
                            start_game_screen(player_data)
                        elif menu_items[selected] == "Shop":
                            shop_screen(player_data)
                        elif menu_items[selected] == "Deck Select":
                            deck_select_screen(player_data)
                        elif menu_items[selected] == "Quick Battle":
                            if len(player_data["deck"]) < 5:
                                notification = "Deck incomplete! Select 5 cards first!"
                                notification_timer = NOTIFICATION_DURATION
                            else:
                                game_loop(player_data, auto_play=False)  # Pass player_data
                        elif menu_items[selected] == "Quit":
                            save_player_data(player_data)
                            pygame.quit()
                            sys.exit()

        pygame.display.flip()
        clock.tick(FPS)

# ==============================
#         PROGRAM START
# ==============================
if __name__ == "__main__":
    player_data = load_player_data()
    title_screen()
    main_menu(player_data)