import random
from typing import Optional, List, Dict, Callable, Deque
from dataclasses import dataclass, field
from enum import Enum
from collections import deque

import pygame

from config import (
    MAX_ENERGY, TYPE_ADVANTAGE, SKILL_TYPES,
    WHITE, BLACK, GRAY, LIGHT_GRAY, DARK_GRAY,
    RED, GREEN, BLUE, YELLOW, ORANGE, PINK, PURPLE
)
from pet import Pet, LearnedSkill
from database import DatabaseManager
from signals import GameSignals


BATTLE_LOG_EVENT = pygame.USEREVENT + 10


class BattlePhase(Enum):
    START = 0
    PLAYER_TURN = 1
    ENEMY_TURN = 2
    ANIMATION = 3
    END = 4


@dataclass
class BattlePet:
    pet: Pet
    current_hp: int
    current_energy: int = 0
    status_ailment: Optional[str] = None
    is_player: bool = True
    animation_offset: int = 0
    is_attacking: bool = False
    
    held_item_data: Optional[Dict] = field(default=None)
    
    def __post_init__(self):
        if self.held_item_data is None:
            from items import InventoryManager
            inv = InventoryManager()
            held_item = inv.get_held_item(self.pet.unique_id)
            if held_item:
                self.held_item_data = {
                    'item_id': held_item.item_id,
                    'name': held_item.name,
                    'effect': held_item.effect
                }
    
    @property
    def hp_percent(self) -> float:
        return self.current_hp / self.pet.stats.max_hp
    
    @property
    def energy_percent(self) -> float:
        return self.current_energy / MAX_ENERGY
    
    @property
    def speed(self) -> int:
        base_speed = self.pet.stats.speed
        if self.held_item_data:
            effect = self.held_item_data.get('effect')
            if effect and hasattr(effect, 'speed_boost'):
                base_speed += effect.speed_boost
        return base_speed
    
    def has_priority_item(self) -> bool:
        if not self.held_item_data:
            return False
        effect = self.held_item_data.get('effect')
        if effect and hasattr(effect, 'priority_chance'):
            return effect.priority_chance > 0
        return False
    
    def get_priority_chance(self) -> float:
        if not self.held_item_data:
            return 0.0
        effect = self.held_item_data.get('effect')
        if effect and hasattr(effect, 'priority_chance'):
            return effect.priority_chance
        return 0.0
    
    def has_survive_kill(self) -> bool:
        if not self.held_item_data:
            return False
        effect = self.held_item_data.get('effect')
        if effect and hasattr(effect, 'survive_kill'):
            return effect.survive_kill
        return False
    
    def get_power_boost(self) -> float:
        if not self.held_item_data:
            return 0.0
        effect = self.held_item_data.get('effect')
        if effect and hasattr(effect, 'power_boost'):
            return effect.power_boost
        return 0.0
    
    def get_hp_cost_per_attack(self) -> float:
        if not self.held_item_data:
            return 0.0
        effect = self.held_item_data.get('effect')
        if effect and hasattr(effect, 'hp_cost_per_attack'):
            return effect.hp_cost_per_attack
        return 0.0


@dataclass
class BattleLogEntry:
    text: str
    color: tuple = BLACK
    is_damage: bool = False
    is_effect: bool = False


@dataclass
class AttackAnimation:
    active: bool = False
    frames: int = 0
    max_frames: int = 20
    attacker_x: int = 0
    attacker_y: int = 0
    target_x: int = 0
    target_y: int = 0
    skill_type: str = 'normal'
    particles: List[Dict] = field(default_factory=list)


class BattleScene:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        
        self.db = DatabaseManager()
        self.signals = GameSignals()
        
        self.phase = BattlePhase.START
        self.player_battle_pet: Optional[BattlePet] = None
        self.enemy_battle_pet: Optional[BattlePet] = None
        
        self.battle_log: List[BattleLogEntry] = []
        self.log_scroll_offset = 0
        
        self.log_event_queue: Deque[BattleLogEntry] = deque()
        
        self.attack_animation = AttackAnimation()
        self.selected_skill_index = 0
        
        self._skill_buttons_locked = False
        
        self.on_battle_end: Optional[Callable] = None
        
        self._player_goes_first = True
        self._quick_claw_triggered = False
        self._enemy_quick_claw_triggered = False
        
        self._init_ui()
    
    def _init_ui(self):
        self.font_large = pygame.font.Font(None, 48)
        self.font_medium = pygame.font.Font(None, 32)
        self.font_small = pygame.font.Font(None, 24)
        
        self.player_pet_rect = pygame.Rect(100, 250, 150, 150)
        self.enemy_pet_rect = pygame.Rect(self.width - 250, 150, 150, 150)
        
        self.player_hp_rect = pygame.Rect(50, 420, 200, 25)
        self.player_energy_rect = pygame.Rect(50, 455, 200, 20)
        
        self.enemy_hp_rect = pygame.Rect(self.width - 250, 120, 200, 25)
        self.enemy_energy_rect = pygame.Rect(self.width - 250, 155, 200, 20)
        
        self.log_rect = pygame.Rect(270, 450, self.width - 540, 120)
        
        skill_width = 200
        skill_height = 70
        skill_gap = 10
        total_width = skill_width * 2 + skill_gap
        start_x = (self.width - total_width) // 2
        
        self.skill_buttons = [
            pygame.Rect(start_x, self.height - 80, skill_width, skill_height),
            pygame.Rect(start_x + skill_width + skill_gap, self.height - 80, skill_width, skill_height),
            pygame.Rect(start_x, self.height - 160, skill_width, skill_height),
            pygame.Rect(start_x + skill_width + skill_gap, self.height - 160, skill_width, skill_height)
        ]
        
        self.skills_display_order = [0, 1, 2, 3]
    
    def start_battle(self, player_pet: Pet, enemy_pet: Pet = None):
        self.phase = BattlePhase.START
        self._skill_buttons_locked = False
        self.log_event_queue.clear()
        
        self.player_battle_pet = BattlePet(
            pet=player_pet,
            current_hp=player_pet.stats.hp,
            current_energy=0,
            is_player=True
        )
        
        if enemy_pet is None:
            enemy_pet = self._generate_enemy(player_pet.level)
        
        self.enemy_battle_pet = BattlePet(
            pet=enemy_pet,
            current_hp=enemy_pet.stats.hp,
            current_energy=0,
            is_player=False
        )
        
        self.battle_log = []
        self._queue_log(f'野生的 {self.enemy_battle_pet.pet.get_display_name()} 出现了！', ORANGE)
        self._queue_log(f'去吧 {self.player_battle_pet.pet.get_display_name()}！', BLUE)
        
        self._player_goes_first = self._calculate_turn_order()
        
        if self._player_goes_first:
            self.phase = BattlePhase.PLAYER_TURN
        else:
            self.phase = BattlePhase.ENEMY_TURN
        
        self.selected_skill_index = 0
    
    def _calculate_turn_order(self) -> bool:
        if not self.player_battle_pet or not self.enemy_battle_pet:
            return True
        
        player_speed = self.player_battle_pet.speed
        enemy_speed = self.enemy_battle_pet.speed
        
        self._quick_claw_triggered = False
        self._enemy_quick_claw_triggered = False
        
        player_priority_chance = self.player_battle_pet.get_priority_chance()
        if player_priority_chance > 0 and random.random() < player_priority_chance:
            self._quick_claw_triggered = True
            self._queue_log(
                f'{self.player_battle_pet.pet.get_display_name()} 的先制之爪发动了！',
                YELLOW
            )
            return True
        
        enemy_priority_chance = self.enemy_battle_pet.get_priority_chance()
        if enemy_priority_chance > 0 and random.random() < enemy_priority_chance:
            self._enemy_quick_claw_triggered = True
            self._queue_log(
                f'{self.enemy_battle_pet.pet.get_display_name()} 的先制之爪发动了！',
                YELLOW
            )
            return False
        
        if player_speed > enemy_speed:
            return True
        elif enemy_speed > player_speed:
            return False
        else:
            return random.random() < 0.5
    
    def _generate_enemy(self, player_level: int) -> Pet:
        base_pets = self.db.get_all_base_pets()
        if not base_pets:
            return Pet.create_from_base('小火龙')
        
        selected_base = random.choice(base_pets)
        enemy = Pet.create_from_base(selected_base['base_pet_name'])
        
        level_diff = random.randint(-2, 2)
        target_level = max(1, min(100, player_level + level_diff))
        
        while enemy.level < target_level:
            enemy.add_exp(enemy.exp_to_next)
        
        enemy.heal()
        return enemy
    
    def _queue_log(self, text: str, color: tuple = BLACK, is_damage: bool = False, is_effect: bool = False):
        entry = BattleLogEntry(text=text, color=color, is_damage=is_damage, is_effect=is_effect)
        self.log_event_queue.append(entry)
        
        event = pygame.event.Event(BATTLE_LOG_EVENT, {'entry': entry})
        pygame.event.post(event)
    
    def _process_log_event(self, event: pygame.event.Event):
        if hasattr(event, 'entry'):
            entry = event.entry
        else:
            entry = event.__dict__.get('entry')
        
        if entry:
            self.battle_log.append(entry)
            
            max_logs = 50
            if len(self.battle_log) > max_logs:
                self.battle_log = self.battle_log[-max_logs:]
    
    def handle_event(self, event: pygame.event.Event):
        if event.type == BATTLE_LOG_EVENT:
            self._process_log_event(event)
    
    def _add_log(self, text: str, color: tuple = BLACK, is_damage: bool = False, is_effect: bool = False):
        self._queue_log(text, color, is_damage, is_effect)
    
    def update(self, dt: float):
        if self.player_battle_pet and self.enemy_battle_pet:
            self.player_battle_pet.animation_offset = max(0, self.player_battle_pet.animation_offset - 2)
            self.enemy_battle_pet.animation_offset = max(0, self.enemy_battle_pet.animation_offset - 2)
        
        if self.attack_animation.active:
            self.attack_animation.frames += 1
            
            if self.attack_animation.frames >= self.attack_animation.max_frames:
                self.attack_animation.active = False
                self.attack_animation.particles = []
                
                self._unlock_skill_buttons()
                
                if self.phase == BattlePhase.ANIMATION:
                    self._next_phase_after_attack()
        
        if self.phase == BattlePhase.PLAYER_TURN:
            pass
        elif self.phase == BattlePhase.ENEMY_TURN:
            self._execute_enemy_turn()
    
    def _lock_skill_buttons(self):
        self._skill_buttons_locked = True
    
    def _unlock_skill_buttons(self):
        self._skill_buttons_locked = False
    
    def _execute_enemy_turn(self):
        if not self.enemy_battle_pet or not self.player_battle_pet:
            return
        
        self.enemy_battle_pet.current_energy = min(MAX_ENERGY, self.enemy_battle_pet.current_energy + 1)
        
        available_skills = []
        for ls in self.enemy_battle_pet.pet.learned_skills:
            if ls.current_pp > 0:
                skill = self.db.get_skill(ls.skill_id)
                if skill and self.enemy_battle_pet.current_energy >= skill['energy_cost']:
                    available_skills.append((ls, skill))
        
        if not available_skills:
            self._queue_log(f'{self.enemy_battle_pet.pet.get_display_name()} 无法使用技能！', GRAY)
            self.phase = BattlePhase.PLAYER_TURN
            return
        
        best_skill = self._select_best_skill(available_skills)
        
        self._execute_attack(self.enemy_battle_pet, self.player_battle_pet, best_skill[0], best_skill[1])
    
    def _select_best_skill(self, available_skills: list) -> tuple:
        if not self.player_battle_pet:
            return available_skills[0]
        
        player_type = self.player_battle_pet.pet.pet_type
        best_score = -1
        best_skill = available_skills[0]
        
        for ls, skill in available_skills:
            score = skill['power'] * (1 + (skill['energy_cost'] * 0.1))
            
            skill_type = skill['type']
            if player_type in TYPE_ADVANTAGE.get(skill_type, []):
                score *= 2.0
            elif skill_type in TYPE_ADVANTAGE.get(player_type, []):
                score *= 0.5
            
            if score > best_score:
                best_score = score
                best_skill = (ls, skill)
        
        return best_skill
    
    def execute_player_attack(self, skill_index: int) -> bool:
        if self.phase != BattlePhase.PLAYER_TURN:
            return False
        
        if self._skill_buttons_locked:
            return False
        
        if not self.player_battle_pet or not self.enemy_battle_pet:
            return False
        
        self.player_battle_pet.current_energy = min(MAX_ENERGY, self.player_battle_pet.current_energy + 1)
        
        if skill_index >= len(self.player_battle_pet.pet.learned_skills):
            return False
        
        learned_skill = self.player_battle_pet.pet.learned_skills[skill_index]
        skill = self.db.get_skill(learned_skill.skill_id)
        
        if not skill:
            return False
        
        if learned_skill.current_pp <= 0:
            self._queue_log(f'{skill["name"]} 的PP已用完！', RED)
            return False
        
        if self.player_battle_pet.current_energy < skill['energy_cost']:
            self._queue_log(f'能量不足！需要 {skill["energy_cost"]} 点能量', RED)
            return False
        
        self._lock_skill_buttons()
        
        self._execute_attack(self.player_battle_pet, self.enemy_battle_pet, learned_skill, skill)
        return True
    
    def _execute_attack(self, attacker: BattlePet, target: BattlePet,
                        learned_skill: LearnedSkill, skill: dict):
        attacker.current_energy -= skill['energy_cost']
        learned_skill.current_pp -= 1
        
        attacker.is_attacking = True
        attacker.animation_offset = 20
        
        self._queue_log(f'{attacker.pet.get_display_name()} 使用了 {skill["name"]}！',
                     SKILL_TYPES.get(skill['type'], (BLACK, ''))[0])
        
        hit_roll = random.randint(1, 100)
        if hit_roll > skill['accuracy']:
            self._queue_log('但没有命中...', GRAY)
            self._finish_attack(attacker, target)
            return
        
        damage = self._calculate_damage(attacker, target, skill)
        
        is_crit = random.random() < attacker.pet.get_crit_chance()
        if is_crit:
            damage = int(damage * 1.5)
            self._queue_log('击中了要害！', ORANGE)
        
        target_max_hp = target.pet.stats.max_hp
        target_current_hp_before = target.current_hp
        
        target.current_hp = max(0, target.current_hp - damage)
        
        if target.has_survive_kill() and target_current_hp_before == target_max_hp and target.current_hp <= 0:
            target.current_hp = 1
            self._queue_log(f'{target.pet.get_display_name()} 气势披带发动，保住了性命！', YELLOW)
        
        target.animation_offset = -15
        
        self._queue_log(f'造成了 {damage} 点伤害！', RED, is_damage=True)
        
        if skill['effect'] and random.randint(1, 100) <= skill['effect_chance']:
            self._apply_status_effect(target, skill['effect'])
        
        hp_cost_percent = attacker.get_hp_cost_per_attack()
        if hp_cost_percent > 0 and damage > 0:
            hp_cost = int(attacker.pet.stats.max_hp * hp_cost_percent)
            attacker.current_hp = max(1, attacker.current_hp - hp_cost)
            self._queue_log(f'{attacker.pet.get_display_name()} 因生命宝珠损失了 {hp_cost} 点HP！', RED)
        
        self._start_attack_animation(attacker, target, skill)
        
        attacker.pet.save()
        target.pet.save()
    
    def _calculate_damage(self, attacker: BattlePet, target: BattlePet, skill: dict) -> int:
        attack_stat = attacker.pet.stats.attack
        defense_stat = target.pet.stats.defense
        
        if skill['type'] in ['fire', 'water', 'grass', 'electric']:
            attack_stat = attacker.pet.stats.sp_attack
            defense_stat = target.pet.stats.sp_defense
        
        base_damage = (
            (2 * attacker.pet.level / 5 + 2) *
            skill['power'] *
            (attack_stat / defense_stat) /
            50 + 2
        )
        
        attacker_type = attacker.pet.pet_type
        skill_type = skill['type']
        if skill_type == attacker_type:
            base_damage *= 1.5
        
        target_type = target.pet.pet_type
        if target_type in TYPE_ADVANTAGE.get(skill_type, []):
            base_damage *= 2.0
            self._queue_log('效果拔群！', GREEN)
        elif skill_type in TYPE_ADVANTAGE.get(target_type, []):
            base_damage *= 0.5
            self._queue_log('效果不佳...', GRAY)
        
        base_damage *= random.uniform(0.85, 1.0)
        
        power_boost = attacker.get_power_boost()
        if power_boost > 0:
            base_damage *= (1.0 + power_boost)
        
        return max(1, int(base_damage))
    
    def _apply_status_effect(self, target: BattlePet, effect: str):
        if target.status_ailment:
            return
        
        target.status_ailment = effect
        effect_names = {
            'burn': '灼伤',
            'paralyze': '麻痹',
            'sleep': '睡眠',
            'poison': '中毒'
        }
        self._queue_log(
            f'{target.pet.get_display_name()} 陷入了 {effect_names.get(effect, effect)} 状态！',
            PURPLE,
            is_effect=True
        )
    
    def _start_attack_animation(self, attacker: BattlePet, target: BattlePet, skill: dict):
        self.attack_animation = AttackAnimation(
            active=True,
            frames=0,
            max_frames=30,
            attacker_x=self.player_pet_rect.centerx if attacker.is_player else self.enemy_pet_rect.centerx,
            attacker_y=self.player_pet_rect.centery if attacker.is_player else self.enemy_pet_rect.centery,
            target_x=self.enemy_pet_rect.centerx if attacker.is_player else self.player_pet_rect.centerx,
            target_y=self.enemy_pet_rect.centery if attacker.is_player else self.player_pet_rect.centery,
            skill_type=skill['type']
        )
        
        for i in range(15):
            self.attack_animation.particles.append({
                'x': self.attack_animation.attacker_x,
                'y': self.attack_animation.attacker_y,
                'progress': i / 15.0,
                'size': random.randint(5, 15)
            })
        
        self.phase = BattlePhase.ANIMATION
    
    def _next_phase_after_attack(self):
        if not self.player_battle_pet or not self.enemy_battle_pet:
            return
        
        if self.enemy_battle_pet.current_hp <= 0:
            self._end_battle(victory=True)
            return
        
        if self.player_battle_pet.current_hp <= 0:
            self._end_battle(victory=False)
            return
        
        if self.player_battle_pet.is_attacking:
            self.player_battle_pet.is_attacking = False
            self.phase = BattlePhase.ENEMY_TURN
        else:
            self.enemy_battle_pet.is_attacking = False
            self.phase = BattlePhase.PLAYER_TURN
    
    def _finish_attack(self, attacker: BattlePet, target: BattlePet):
        attacker.is_attacking = False
        self._unlock_skill_buttons()
        
        if target.current_hp <= 0:
            self._end_battle(victory=attacker.is_player)
        elif attacker.is_player:
            self.phase = BattlePhase.ENEMY_TURN
        else:
            self.phase = BattlePhase.PLAYER_TURN
    
    def _end_battle(self, victory: bool):
        self.phase = BattlePhase.END
        self._unlock_skill_buttons()
        
        if not self.player_battle_pet:
            return
        
        if victory:
            exp_gain = random.randint(30, 60) * self.enemy_battle_pet.pet.level // 10
            affection_gain = random.randint(5, 15)
            
            self._queue_log(f'{self.player_battle_pet.pet.get_display_name()} 获胜了！', GREEN)
            self._queue_log(f'获得 {exp_gain} 经验值！', YELLOW)
            self._queue_log(f'亲密度 +{affection_gain}！', PINK)
            
            leveled_up = self.player_battle_pet.pet.add_exp(exp_gain)
            self.player_battle_pet.pet.add_affection(affection_gain)
            
            if leveled_up:
                self._queue_log(f'{self.player_battle_pet.pet.get_display_name()} 升级了！', ORANGE)
        else:
            affection_loss = random.randint(3, 8)
            self._queue_log(f'{self.player_battle_pet.pet.get_display_name()} 倒下了...', RED)
            self._queue_log(f'亲密度 -{affection_loss}', GRAY)
            self.player_battle_pet.pet.add_affection(-affection_loss)
        
        self.player_battle_pet.pet.stats.hp = self.player_battle_pet.current_hp
        self.player_battle_pet.pet.save()
        
        self.signals.battle_complete.emit(victory, self.player_battle_pet.pet.unique_id)
        
        if self.on_battle_end:
            self.on_battle_end(victory, self.player_battle_pet.pet)
    
    def render(self):
        self.screen.fill((180, 220, 255))
        
        self._render_battle_ground()
        self._render_pets()
        self._render_bars()
        self._render_battle_log()
        self._render_skill_buttons()
        self._render_animation()
        
        phase_text = {
            BattlePhase.START: '战斗开始',
            BattlePhase.PLAYER_TURN: '你的回合',
            BattlePhase.ENEMY_TURN: '敌方回合',
            BattlePhase.ANIMATION: '攻击中...',
            BattlePhase.END: '战斗结束'
        }.get(self.phase, '')
        
        if self._skill_buttons_locked:
            phase_text = '动画播放中...'
        
        text = self.font_medium.render(phase_text, True, BLACK)
        text_rect = text.get_rect(center=(self.width // 2, 50))
        self.screen.blit(text, text_rect)
    
    def _render_battle_ground(self):
        ground_rect = pygame.Rect(0, self.height // 2, self.width, self.height // 2)
        pygame.draw.rect(self.screen, (100, 200, 100), ground_rect)
        
        platform1 = pygame.Rect(50, self.height // 2 + 50, 250, 30)
        platform2 = pygame.Rect(self.width - 300, self.height // 2 - 50, 250, 30)
        
        pygame.draw.ellipse(self.screen, (80, 160, 80), platform1)
        pygame.draw.ellipse(self.screen, (80, 160, 80), platform2)
    
    def _render_pets(self):
        if self.player_battle_pet:
            rect = self.player_pet_rect.copy()
            rect.y += self.player_battle_pet.animation_offset
            
            pet_color = SKILL_TYPES.get(self.player_battle_pet.pet.pet_type, (GRAY, ''))[0]
            pygame.draw.ellipse(self.screen, pet_color, rect)
            pygame.draw.ellipse(self.screen, BLACK, rect, 3)
            
            name = self.font_medium.render(self.player_battle_pet.pet.get_display_name(), True, BLACK)
            name_rect = name.get_rect(midtop=(rect.centerx, rect.bottom + 5))
            self.screen.blit(name, name_rect)
        
        if self.enemy_battle_pet:
            rect = self.enemy_pet_rect.copy()
            rect.y += self.enemy_battle_pet.animation_offset
            
            pet_color = SKILL_TYPES.get(self.enemy_battle_pet.pet.pet_type, (GRAY, ''))[0]
            pygame.draw.ellipse(self.screen, pet_color, rect)
            pygame.draw.ellipse(self.screen, BLACK, rect, 3)
            
            name = self.font_medium.render(self.enemy_battle_pet.pet.get_display_name(), True, BLACK)
            name_rect = name.get_rect(midtop=(rect.centerx, rect.bottom + 5))
            self.screen.blit(name, name_rect)
    
    def _render_bars(self):
        if self.player_battle_pet:
            pygame.draw.rect(self.screen, GRAY, self.player_hp_rect, border_radius=5)
            hp_fill = int(self.player_hp_rect.width * self.player_battle_pet.hp_percent)
            if hp_fill > 0:
                fill_rect = pygame.Rect(
                    self.player_hp_rect.x,
                    self.player_hp_rect.y,
                    hp_fill,
                    self.player_hp_rect.height
                )
                pygame.draw.rect(self.screen, GREEN if self.player_battle_pet.hp_percent > 0.5 else 
                                          YELLOW if self.player_battle_pet.hp_percent > 0.2 else RED,
                               fill_rect, border_radius=5)
            
            hp_text = self.font_small.render(
                f'HP: {self.player_battle_pet.current_hp}/{self.player_battle_pet.pet.stats.max_hp}',
                True, BLACK
            )
            self.screen.blit(hp_text, (self.player_hp_rect.x, self.player_hp_rect.y - 20))
            
            pygame.draw.rect(self.screen, GRAY, self.player_energy_rect, border_radius=3)
            energy_fill = int(self.player_energy_rect.width * self.player_battle_pet.energy_percent)
            if energy_fill > 0:
                fill_rect = pygame.Rect(
                    self.player_energy_rect.x,
                    self.player_energy_rect.y,
                    energy_fill,
                    self.player_energy_rect.height
                )
                pygame.draw.rect(self.screen, BLUE, fill_rect, border_radius=3)
            
            energy_text = self.font_small.render(
                f'能量: {self.player_battle_pet.current_energy}/{MAX_ENERGY}',
                True, BLACK
            )
            self.screen.blit(energy_text, (self.player_energy_rect.x, self.player_energy_rect.y - 15))
        
        if self.enemy_battle_pet:
            pygame.draw.rect(self.screen, GRAY, self.enemy_hp_rect, border_radius=5)
            hp_fill = int(self.enemy_hp_rect.width * self.enemy_battle_pet.hp_percent)
            if hp_fill > 0:
                fill_rect = pygame.Rect(
                    self.enemy_hp_rect.x,
                    self.enemy_hp_rect.y,
                    hp_fill,
                    self.enemy_hp_rect.height
                )
                pygame.draw.rect(self.screen, GREEN if self.enemy_battle_pet.hp_percent > 0.5 else 
                                          YELLOW if self.enemy_battle_pet.hp_percent > 0.2 else RED,
                               fill_rect, border_radius=5)
            
            hp_text = self.font_small.render(
                f'HP: {self.enemy_battle_pet.current_hp}/{self.enemy_battle_pet.pet.stats.max_hp}',
                True, BLACK
            )
            self.screen.blit(hp_text, (self.enemy_hp_rect.x, self.enemy_hp_rect.y - 20))
            
            pygame.draw.rect(self.screen, GRAY, self.enemy_energy_rect, border_radius=3)
            energy_fill = int(self.enemy_energy_rect.width * self.enemy_battle_pet.energy_percent)
            if energy_fill > 0:
                fill_rect = pygame.Rect(
                    self.enemy_energy_rect.x,
                    self.enemy_energy_rect.y,
                    energy_fill,
                    self.enemy_energy_rect.height
                )
                pygame.draw.rect(self.screen, BLUE, fill_rect, border_radius=3)
    
    def _render_battle_log(self):
        pygame.draw.rect(self.screen, (240, 240, 240), self.log_rect)
        pygame.draw.rect(self.screen, BLACK, self.log_rect, 2)
        
        line_height = 22
        visible_lines = self.log_rect.height // line_height
        
        start_idx = max(0, len(self.battle_log) - visible_lines)
        
        for i, entry in enumerate(self.battle_log[start_idx:]):
            text = self.font_small.render(entry.text, True, entry.color)
            text_rect = text.get_rect(
                x=self.log_rect.x + 10,
                y=self.log_rect.y + 5 + i * line_height
            )
            self.screen.blit(text, text_rect)
    
    def _render_skill_buttons(self):
        if not self.player_battle_pet:
            return
        
        skills = self.player_battle_pet.pet.learned_skills
        
        for i, btn_rect in enumerate(self.skill_buttons):
            if i >= len(skills):
                pygame.draw.rect(self.screen, DARK_GRAY, btn_rect, border_radius=8)
                continue
            
            skill = self.db.get_skill(skills[i].skill_id)
            if not skill:
                continue
            
            is_selected = (i == self.selected_skill_index)
            can_use = (skills[i].current_pp > 0 and 
                      self.player_battle_pet.current_energy >= skill['energy_cost'])
            
            if self._skill_buttons_locked:
                color = DARK_GRAY
            elif is_selected and self.phase == BattlePhase.PLAYER_TURN:
                color = ORANGE
            elif can_use:
                color = LIGHT_GRAY
            else:
                color = DARK_GRAY
            
            pygame.draw.rect(self.screen, color, btn_rect, border_radius=8)
            pygame.draw.rect(self.screen, BLACK, btn_rect, 2, border_radius=8)
            
            name_color = SKILL_TYPES.get(skill['type'], (BLACK, ''))[0]
            name = self.font_medium.render(skill['name'], True, name_color)
            name_rect = name.get_rect(midtop=(btn_rect.centerx, btn_rect.y + 5))
            self.screen.blit(name, name_rect)
            
            info = self.font_small.render(
                f'能量:{skill["energy_cost"]} PP:{skills[i].current_pp}/{skill["max_uses"]}',
                True, BLACK
            )
            info_rect = info.get_rect(midbottom=(btn_rect.centerx, btn_rect.bottom - 5))
            self.screen.blit(info, info_rect)
            
            if self._skill_buttons_locked:
                overlay = btn_rect.copy()
                overlay_surface = pygame.Surface((overlay.width, overlay.height), pygame.SRCALPHA)
                overlay_surface.fill((0, 0, 0, 100))
                self.screen.blit(overlay_surface, (overlay.x, overlay.y))
                
                lock_text = self.font_small.render('动画中', True, WHITE)
                lock_rect = lock_text.get_rect(center=btn_rect.center)
                self.screen.blit(lock_text, lock_rect)
    
    def _render_animation(self):
        if not self.attack_animation.active:
            return
        
        progress = self.attack_animation.frames / self.attack_animation.max_frames
        
        for particle in self.attack_animation.particles:
            particle_progress = (particle['progress'] + progress) % 1.0
            
            x = int(
                self.attack_animation.attacker_x +
                (self.attack_animation.target_x - self.attack_animation.attacker_x) * particle_progress
            )
            y = int(
                self.attack_animation.attacker_y +
                (self.attack_animation.target_y - self.attack_animation.attacker_y) * particle_progress
            )
            
            color = SKILL_TYPES.get(self.attack_animation.skill_type, (YELLOW, ''))[0]
            alpha = int(255 * (1 - particle_progress))
            
            surface = pygame.Surface((particle['size'] * 2, particle['size'] * 2), pygame.SRCALPHA)
            pygame.draw.circle(surface, (*color, alpha),
                             (particle['size'], particle['size']), particle['size'])
            self.screen.blit(surface, (x - particle['size'], y - particle['size']))
    
    def handle_click(self, pos: tuple) -> bool:
        if self.phase != BattlePhase.PLAYER_TURN:
            return False
        
        if self._skill_buttons_locked:
            return False
        
        for i, btn_rect in enumerate(self.skill_buttons):
            if btn_rect.collidepoint(pos):
                self.selected_skill_index = i
                return self.execute_player_attack(i)
        
        return False
    
    def handle_key(self, key):
        if self.phase != BattlePhase.PLAYER_TURN:
            return False
        
        if self._skill_buttons_locked:
            return False
        
        if key == pygame.K_UP:
            self.selected_skill_index = (self.selected_skill_index - 2) % 4
            return True
        elif key == pygame.K_DOWN:
            self.selected_skill_index = (self.selected_skill_index + 2) % 4
            return True
        elif key == pygame.K_LEFT:
            self.selected_skill_index = (self.selected_skill_index - 1) % 4
            return True
        elif key == pygame.K_RIGHT:
            self.selected_skill_index = (self.selected_skill_index + 1) % 4
            return True
        elif key == pygame.K_RETURN or key == pygame.K_SPACE:
            return self.execute_player_attack(self.selected_skill_index)
        
        return False
