import pygame
import random
import time

# ขนาดหน้าจอ
WIDTH, HEIGHT = 800, 600
GRID_SIZE = 32
PLAYER_SPEED = 5

# กำหนดสี
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GREEN = (0, 255, 0)
RED = (255, 0, 0)

# เริ่มต้น pygame
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Maze Game")

# ฟอนต์
font = pygame.font.Font(None, 36)

# สร้างตัวละคร
player = pygame.Rect(100, 100, GRID_SIZE, GRID_SIZE)
player_health = 100
player_strength = 10
player_defense = 5
player_money = 10000
player_speed = 5

# สร้างมอนสเตอร์
class Monster:
    def __init__(self):
        self.rect = pygame.Rect(random.randint(0, WIDTH // GRID_SIZE - 1) * GRID_SIZE,
                                random.randint(0, HEIGHT // GRID_SIZE - 1) * GRID_SIZE,
                                GRID_SIZE, GRID_SIZE)
        self.health = random.randint(20, 100)
        self.attack = random.randint(5, 20)
        self.defense = random.randint(1, 10)
        self.name = f"Monster{random.randint(1, 100)}"

    def draw(self):
        pygame.draw.rect(screen, RED, self.rect)
        health_text = font.render(f"HP: {self.health}", True, BLACK)
        screen.blit(health_text, (self.rect.x, self.rect.y - 20))

    def attack_player(self):
        global player_health
        damage = max(0, self.attack - player_defense)
        player_health -= damage
        return damage

# สร้างแผนที่แบบสุ่ม
def generate_maze():
    rows = HEIGHT // GRID_SIZE
    cols = WIDTH // GRID_SIZE
    maze = [[0 for _ in range(cols)] for _ in range(rows)]

    for i in range(rows):
        for j in range(cols):
            if random.random() < 0.3:
                maze[i][j] = 1  # กำแพง
            else:
                maze[i][j] = 0  # ช่องทางเดิน

    maze[0][0] = 0  # จุดเริ่มต้น
    maze[rows-1][cols-1] = 0  # จุดปลายทาง

    return maze

# ฟังก์ชันในการวาดแผนที่
def draw_maze(maze):
    for i in range(len(maze)):
        for j in range(len(maze[i])):
            if maze[i][j] == 1:
                pygame.draw.rect(screen, BLACK, (j * GRID_SIZE, i * GRID_SIZE, GRID_SIZE, GRID_SIZE))
            else:
                pygame.draw.rect(screen, WHITE, (j * GRID_SIZE, i * GRID_SIZE, GRID_SIZE, GRID_SIZE))

# ฟังก์ชันหลักของเกม
def game():
    global player_money, player_strength, player_defense, player_speed, player_health
    running = True
    maze = generate_maze()
    monsters = [Monster() for _ in range(3)]  # สุ่มมอนสเตอร์ 3 ตัว
    target_position = None
    move_x, move_y = 0, 0
    target_reached = False

    while running:
        screen.fill(WHITE)
        draw_maze(maze)

        # วาดตัวละคร
        pygame.draw.rect(screen, GREEN, player)

        # วาดมอนสเตอร์
        for monster in monsters:
            monster.draw()

        # แสดงเงินในกระเป๋า
        money_text = font.render(f"Money: {player_money}", True, BLACK)
        screen.blit(money_text, (10, 10))

        # แสดงสถานะของตัวละคร
        stats_text = font.render(f"STR: {player_strength} | DEF: {player_defense} | HP: {player_health}", True, BLACK)
        screen.blit(stats_text, (WIDTH - 300, 10))

        # ตรวจสอบเหตุการณ์ต่างๆ
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:  # คลิกซ้าย
                target_x, target_y = pygame.mouse.get_pos()

                # คำนวณตำแหน่งที่ต้องการเดินไป
                target_position = pygame.Rect(target_x - target_x % GRID_SIZE, target_y - target_y % GRID_SIZE, GRID_SIZE, GRID_SIZE)
                move_x = (target_position.x - player.x) // GRID_SIZE
                move_y = (target_position.y - player.y) // GRID_SIZE
                target_reached = False

        # เดินไปยังตำแหน่งที่คลิก
        if not target_reached:
            if move_x != 0:
                player.x += (move_x // abs(move_x)) * GRID_SIZE
                if player.x == target_position.x:
                    move_x = 0
            if move_y != 0:
                player.y += (move_y // abs(move_y)) * GRID_SIZE
                if player.y == target_position.y:
                    move_y = 0

            if move_x == 0 and move_y == 0:
                target_reached = True

        # โจมตีมอนสเตอร์
        for monster in monsters:
            if player.colliderect(monster.rect):
                damage = monster.attack_player()
                attack_text = font.render(f"{monster.name} attacks! -{damage} HP", True, BLACK)
                screen.blit(attack_text, (WIDTH // 2, HEIGHT // 2))
                pygame.display.update()
                time.sleep(1)  # รอ 1 วินาทีเพื่อให้เห็นผลการโจมตี

        # อัปเดตหน้าจอ
        pygame.display.update()

    pygame.quit()

# เรียกใช้เกม
game()
