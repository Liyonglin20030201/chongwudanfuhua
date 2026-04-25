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

ITEM_TYPES = {
    'evolution': '进化道具',
    'battle': '战斗道具',
    'held': '携带道具',
    'food': '食物',
    'skill_machine': '技能机器'
}

PET_GENDERS = ['male', 'female', 'genderless']
GENDER_NAMES = {'male': '♂', 'female': '♀', 'genderless': '-'}

BREEDING_COOLDOWN_SECONDS = 86400
MUTATION_CHANCE = 0.05

ASSETS_PATH = 'assets'
BGM_PATH = f'{ASSETS_PATH}/bgm'
SFX_PATH = f'{ASSETS_PATH}/sfx'

DEFAULT_VOLUME = 80
MAX_VOLUME = 100
MIN_VOLUME = 0

BGM_SCENES = {
    'main': f'{BGM_PATH}/main_menu.mp3',
    'incubation': f'{BGM_PATH}/incubation.mp3',
    'battle': f'{BGM_PATH}/battle.mp3',
    'affection': f'{BGM_PATH}/affection.mp3',
    'victory': f'{BGM_PATH}/victory.mp3',
    'defeat': f'{BGM_PATH}/defeat.mp3'
}

SFX_EVENTS = {
    'click': f'{SFX_PATH}/click.wav',
    'level_up': f'{SFX_PATH}/level_up.wav',
    'evolution': f'{SFX_PATH}/evolution.wav',
    'attack': f'{SFX_PATH}/attack.wav',
    'heal': f'{SFX_PATH}/heal.wav',
    'damage': f'{SFX_PATH}/damage.wav',
    'skill_learn': f'{SFX_PATH}/skill_learn.wav',
    'incubation_crack': f'{SFX_PATH}/incubation_crack.wav',
    'hatch': f'{SFX_PATH}/hatch.wav',
    'item_use': f'{SFX_PATH}/item_use.wav',
    'affection_up': f'{SFX_PATH}/affection_up.wav',
    'breeding': f'{SFX_PATH}/breeding.wav'
}
