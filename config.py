SCREEN_WIDTH = 1200
SCREEN_HEIGHT = 800
FPS = 60

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (128, 128, 128)
LIGHT_GRAY = (200, 200, 200)
DARK_GRAY = (64, 64, 64)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
ORANGE = (255, 165, 0)
PURPLE = (128, 0, 128)
BROWN = (165, 42, 42)
PINK = (255, 192, 203)

SKILL_TYPES = {
    'fire': (ORANGE, '火'),
    'water': (BLUE, '水'),
    'grass': (GREEN, '草'),
    'electric': (YELLOW, '电'),
    'fighting': (BROWN, '格斗'),
    'normal': (GRAY, '普通')
}

TYPE_ADVANTAGE = {
    'fire': ['grass'],
    'water': ['fire'],
    'grass': ['water'],
    'electric': ['water'],
    'fighting': ['normal'],
    'normal': []
}

INCUBATION_STAGES = 3
STAGE_DURATION = 600
PET_INTERACTION = 120

MAX_AFFECTION = 255
MAX_ENERGY = 10
MAX_LEVEL = 100

EVOLUTION_LEVEL_1 = 20
EVOLUTION_LEVEL_2 = 40

AFFECTION_THRESHOLD_LOW = 50
AFFECTION_THRESHOLD_MEDIUM = 100
AFFECTION_THRESHOLD_HIGH = 200

STATUS_AILMENTS = {
    'burn': '灼伤',
    'paralyze': '麻痹',
    'sleep': '睡眠',
    'poison': '中毒'
}

DATABASE_PATH = 'pet_game.db'
