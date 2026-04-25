import random
import json
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

from config import MAX_AFFECTION, EVOLUTION_LEVEL_1, EVOLUTION_LEVEL_2, PET_GENDERS, GENDER_NAMES
from database import DatabaseManager
from signals import GameSignals


@dataclass
class PetStats:
    hp: int = 0
    max_hp: int = 0
    attack: int = 0
    defense: int = 0
    sp_attack: int = 0
    sp_defense: int = 0
    speed: int = 0


class LearnedSkill:
    def __init__(self, skill_id: int, current_pp: int, max_pp: int):
        self.skill_id = skill_id
        self.current_pp = current_pp
        self.max_pp = max_pp
    
    def to_dict(self) -> Dict:
        return {
            'id': self.skill_id,
            'pp': self.current_pp,
            'max_pp': self.max_pp
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'LearnedSkill':
        return cls(
            skill_id=data.get('id', 0),
            current_pp=data.get('pp', data.get('max_pp', 10)),
            max_pp=data.get('max_pp', data.get('pp', 10))
        )


class Pet:
    def __init__(self, unique_id: str = None):
        self.unique_id = unique_id
        self.nickname = ''
        self.base_name = ''
        self.current_stage = 'base'
        self.pet_type = 'normal'
        self.gender: str = 'genderless'
        
        self.level = 1
        self.exp = 0
        self.exp_to_next = 100
        
        self.stats = PetStats()
        self.affection = 50
        self.learned_skills: List[LearnedSkill] = []
        
        self.gene_sequence = {}
        self.parent_genes = {}
        
        self.status_ailment = None
        self.is_hatching = False
        self.held_item_id: Optional[str] = None
        
        self._db = DatabaseManager()
        self._signals = GameSignals()
    
    @classmethod
    def create_from_base(cls, base_name: str, nickname: str = None) -> 'Pet':
        db = DatabaseManager()
        base_pet = db.get_base_pet(base_name)
        
        if not base_pet:
            raise ValueError(f'Base pet {base_name} not found')
        
        gene_data = json.loads(base_pet['gene_data'])
        wild_factors = db.get_random_wild_factors()
        
        base_stats = PetStats(
            hp=45 + wild_factors['hp'],
            max_hp=45 + wild_factors['hp'],
            attack=50 + wild_factors['attack'],
            defense=50 + wild_factors['defense'],
            sp_attack=50 + wild_factors['sp_attack'],
            sp_defense=50 + wild_factors['sp_defense'],
            speed=45 + wild_factors['speed']
        )
        
        pet = cls()
        pet.nickname = nickname or base_name
        pet.base_name = base_name
        pet.current_stage = 'base'
        pet.pet_type = base_pet['base_pet_type']
        pet.gender = random.choice(['male', 'female']) if random.random() < 0.8 else 'genderless'
        pet.level = 1
        pet.exp = 0
        pet.exp_to_next = 100
        pet.stats = base_stats
        pet.affection = 50
        pet.gene_sequence = gene_data
        pet.parent_genes = {}
        pet.held_item_id = None
        
        pet.learned_skills = cls._generate_initial_skills(db, base_name, 1, 50)
        
        pet_data = {
            'nickname': pet.nickname,
            'base_name': pet.base_name,
            'current_stage': pet.current_stage,
            'gender': pet.gender,
            'level': pet.level,
            'exp': pet.exp,
            'exp_to_next': pet.exp_to_next,
            'hp': pet.stats.hp,
            'max_hp': pet.stats.max_hp,
            'attack': pet.stats.attack,
            'defense': pet.stats.defense,
            'sp_attack': pet.stats.sp_attack,
            'sp_defense': pet.stats.sp_defense,
            'speed': pet.stats.speed,
            'affection': pet.affection,
            'learned_skills': [s.to_dict() for s in pet.learned_skills],
            'gene_sequence': pet.gene_sequence,
            'parent_genes': pet.parent_genes,
            'held_item': pet.held_item_id
        }
        
        pet.unique_id = db.create_player_pet(pet_data)
        
        return pet
    
    @staticmethod
    def _generate_initial_skills(db: DatabaseManager, base_name: str, 
                                  level: int, affection: int) -> List['LearnedSkill']:
        all_available_skills = db.get_pet_skills(base_name)
        
        inherited_skill_ids = set()
        
        for skill in all_available_skills:
            can_learn = (skill['learn_level'] <= level and skill['learn_affection'] <= affection)
            
            if can_learn or random.random() < 0.6:
                inherited_skill_ids.add(skill['id'])
        
        extra_skills = [s for s in all_available_skills if s['id'] not in inherited_skill_ids]
        random.shuffle(extra_skills)
        for skill in extra_skills[:2]:
            inherited_skill_ids.add(skill['id'])
        
        result_skills = []
        for skill_id in list(inherited_skill_ids)[:4]:
            skill = db.get_skill(skill_id)
            if skill:
                result_skills.append(LearnedSkill(
                    skill_id=skill_id,
                    current_pp=skill['max_uses'],
                    max_pp=skill['max_uses']
                ))
        
        if not result_skills:
            for skill in all_available_skills[:4]:
                result_skills.append(LearnedSkill(
                    skill_id=skill['id'],
                    current_pp=skill['max_uses'],
                    max_pp=skill['max_uses']
                ))
        
        return result_skills
    
    @classmethod
    def load_from_db(cls, unique_id: str) -> Optional['Pet']:
        db = DatabaseManager()
        pet_data = db.get_player_pet(unique_id)
        
        if not pet_data:
            return None
        
        pet = cls(unique_id=unique_id)
        pet.nickname = pet_data['nickname']
        pet.base_name = pet_data['base_name']
        pet.current_stage = pet_data['current_stage']
        pet.gender = pet_data.get('gender', 'genderless')
        pet.held_item_id = pet_data.get('held_item')
        pet.level = pet_data['level']
        pet.exp = pet_data['exp']
        pet.exp_to_next = pet_data['exp_to_next']
        
        pet.stats = PetStats(
            hp=pet_data['hp'],
            max_hp=pet_data['max_hp'],
            attack=pet_data['attack'],
            defense=pet_data['defense'],
            sp_attack=pet_data['sp_attack'],
            sp_defense=pet_data['sp_defense'],
            speed=pet_data['speed']
        )
        
        pet.affection = pet_data['affection']
        pet.learned_skills = [LearnedSkill.from_dict(s) for s in pet_data['learned_skills']]
        pet.gene_sequence = pet_data['gene_sequence']
        pet.parent_genes = pet_data['parent_genes']
        pet.status_ailment = pet_data['status_ailment']
        
        base_pet = db.get_base_pet(pet.base_name)
        if base_pet:
            if pet.current_stage == 'base':
                pet.pet_type = base_pet['base_pet_type']
            elif pet.current_stage == 'branch1' and base_pet['branch1_type']:
                pet.pet_type = base_pet['branch1_type']
            elif pet.current_stage == 'branch2' and base_pet['branch2_type']:
                pet.pet_type = base_pet['branch2_type']
        
        return pet
    
    def save(self):
        if not self.unique_id:
            return
        
        updates = {
            'nickname': self.nickname,
            'current_stage': self.current_stage,
            'gender': self.gender,
            'level': self.level,
            'exp': self.exp,
            'exp_to_next': self.exp_to_next,
            'hp': self.stats.hp,
            'max_hp': self.stats.max_hp,
            'attack': self.stats.attack,
            'defense': self.stats.defense,
            'sp_attack': self.stats.sp_attack,
            'sp_defense': self.stats.sp_defense,
            'speed': self.stats.speed,
            'affection': self.affection,
            'learned_skills': [s.to_dict() for s in self.learned_skills],
            'gene_sequence': self.gene_sequence,
            'parent_genes': self.parent_genes,
            'status_ailment': self.status_ailment,
            'held_item': self.held_item_id
        }
        
        self._db.update_pet(self.unique_id, updates)
    
    def add_affection(self, amount: int):
        old_affection = self.affection
        self.affection = min(MAX_AFFECTION, max(0, self.affection + amount))
        
        if old_affection != self.affection:
            self._signals.affection_changed.emit(self.unique_id, self.affection)
            self.save()
    
    def add_exp(self, amount: int) -> bool:
        self.exp += amount
        leveled_up = False
        
        while self.exp >= self.exp_to_next and self.level < 100:
            self.exp -= self.exp_to_next
            self.level += 1
            self.exp_to_next = int(self.exp_to_next * 1.5)
            
            self._level_up_stats()
            self._check_evolution()
            self._check_skill_learning()
            
            leveled_up = True
            self._signals.level_up.emit(self.unique_id, self.level)
        
        self.save()
        return leveled_up
    
    def _level_up_stats(self):
        base_pet = self._db.get_base_pet(self.base_name)
        if not base_pet:
            return
        
        wild_factors = json.loads(base_pet.get('wild_factor_pool', '{}'))
        
        self.stats.max_hp += random.randint(2, 4) + wild_factors.get('hp', 0) // 5
        self.stats.attack += random.randint(1, 3) + wild_factors.get('attack', 0) // 5
        self.stats.defense += random.randint(1, 3) + wild_factors.get('defense', 0) // 5
        self.stats.sp_attack += random.randint(1, 3) + wild_factors.get('sp_attack', 0) // 5
        self.stats.sp_defense += random.randint(1, 3) + wild_factors.get('sp_defense', 0) // 5
        self.stats.speed += random.randint(1, 2) + wild_factors.get('speed', 0) // 5
        
        self.stats.hp = self.stats.max_hp
    
    def _check_evolution(self):
        base_pet = self._db.get_base_pet(self.base_name)
        if not base_pet:
            return
        
        recessive = self.gene_sequence.get('recessive', {})
        
        if self.level >= EVOLUTION_LEVEL_1 and self.current_stage == 'base':
            if base_pet['branch1_name']:
                meets_condition = (
                    self.affection >= base_pet['branch1_affection'] and
                    (base_pet['branch1_item'] is None or base_pet['branch1_item'] == 'None')
                )
                
                if meets_condition:
                    if recessive.get('pattern') == 'wings' and random.random() < 0.3:
                        self.current_stage = 'branch1'
                        if base_pet['branch1_type']:
                            self.pet_type = base_pet['branch1_type']
                        self._signals.pet_evolved.emit(self.unique_id, 'branch1')
        
        if self.level >= EVOLUTION_LEVEL_2 and self.current_stage == 'branch1':
            if base_pet['branch2_name']:
                meets_condition = (
                    self.affection >= base_pet['branch2_affection'] and
                    (base_pet['branch2_item'] is None or base_pet['branch2_item'] == 'None')
                )
                
                if meets_condition:
                    if recessive.get('pattern') == 'flower' and random.random() < 0.3:
                        self.current_stage = 'branch2'
                        if base_pet['branch2_type']:
                            self.pet_type = base_pet['branch2_type']
                        self._signals.pet_evolved.emit(self.unique_id, 'branch2')
    
    def _check_skill_learning(self):
        available_skills = self._db.get_pet_skills(self.base_name)
        
        for skill in available_skills:
            already_learned = any(ls.skill_id == skill['id'] for ls in self.learned_skills)
            
            if already_learned:
                continue
            
            can_learn = (
                self.level >= skill['learn_level'] and
                self.affection >= skill['learn_affection']
            )
            
            if can_learn and len(self.learned_skills) < 4:
                learn_chance = 0.5 + (self.affection / MAX_AFFECTION) * 0.3
                
                if random.random() < learn_chance:
                    new_skill = LearnedSkill(
                        skill_id=skill['id'],
                        current_pp=skill['max_uses'],
                        max_pp=skill['max_uses']
                    )
                    self.learned_skills.append(new_skill)
                    self._signals.skill_learned.emit(self.unique_id, skill['name'])
    
    def get_display_name(self) -> str:
        base_pet = self._db.get_base_pet(self.base_name)
        if not base_pet:
            return self.nickname
        
        if self.current_stage == 'base':
            return base_pet['base_pet_name']
        elif self.current_stage == 'branch1' and base_pet['branch1_name']:
            return base_pet['branch1_name']
        elif self.current_stage == 'branch2' and base_pet['branch2_name']:
            return base_pet['branch2_name']
        
        return self.nickname
    
    def get_crit_chance(self) -> float:
        base_chance = 0.0625
        affection_bonus = (self.affection / MAX_AFFECTION) * 0.1
        return base_chance + affection_bonus
    
    def heal(self):
        self.stats.hp = self.stats.max_hp
        self.status_ailment = None
        for skill in self.learned_skills:
            skill.current_pp = skill.max_pp
        self.save()
    
    def get_full_stats(self) -> Dict:
        return {
            'unique_id': self.unique_id,
            'nickname': self.nickname,
            'display_name': self.get_display_name(),
            'base_name': self.base_name,
            'current_stage': self.current_stage,
            'pet_type': self.pet_type,
            'gender': self.gender,
            'level': self.level,
            'exp': self.exp,
            'exp_to_next': self.exp_to_next,
            'stats': {
                'hp': self.stats.hp,
                'max_hp': self.stats.max_hp,
                'attack': self.stats.attack,
                'defense': self.stats.defense,
                'sp_attack': self.stats.sp_attack,
                'sp_defense': self.stats.sp_defense,
                'speed': self.stats.speed
            },
            'affection': self.affection,
            'crit_chance': self.get_crit_chance(),
            'status_ailment': self.status_ailment,
            'held_item_id': self.held_item_id
        }
    
    def get_gender_display(self) -> str:
        return GENDER_NAMES.get(self.gender, '-')
    
    def can_breed_with(self, other: 'Pet') -> bool:
        if self.unique_id == other.unique_id:
            return False
        if self.gender == 'genderless' or other.gender == 'genderless':
            return False
        if self.gender == other.gender:
            return False
        if self.base_name != other.base_name:
            return False
        return True
    
    def forget_skill(self, skill_index: int) -> bool:
        if skill_index < 0 or skill_index >= len(self.learned_skills):
            return False
        
        skill_to_forget = self.learned_skills[skill_index]
        self._db.add_forgotten_skill(self.unique_id, skill_to_forget.skill_id)
        
        forgotten_skill = self.learned_skills.pop(skill_index)
        skill_data = self._db.get_skill(forgotten_skill.skill_id)
        skill_name = skill_data['name'] if skill_data else 'Unknown'
        
        self._signals.skill_forgotten.emit(self.unique_id, skill_name)
        self.save()
        return True
    
    def replace_skill(self, old_skill_index: int, new_skill_id: int) -> bool:
        if old_skill_index < 0 or old_skill_index >= len(self.learned_skills):
            return False
        
        skill_data = self._db.get_skill(new_skill_id)
        if not skill_data:
            return False
        
        already_learned = any(ls.skill_id == new_skill_id for ls in self.learned_skills)
        if already_learned:
            return False
        
        old_skill = self.learned_skills[old_skill_index]
        self._db.add_forgotten_skill(self.unique_id, old_skill.skill_id)
        
        old_skill_data = self._db.get_skill(old_skill.skill_id)
        old_skill_name = old_skill_data['name'] if old_skill_data else 'Unknown'
        
        new_skill = LearnedSkill(
            skill_id=new_skill_id,
            current_pp=skill_data['max_uses'],
            max_pp=skill_data['max_uses']
        )
        self.learned_skills[old_skill_index] = new_skill
        
        self._signals.skill_replaced.emit(self.unique_id, old_skill_name, skill_data['name'])
        self.save()
        return True
    
    def get_forgotten_skills(self) -> List[Dict]:
        return self._db.get_forgotten_skills(self.unique_id)
    
    def relearn_skill(self, skill_id: int) -> bool:
        forgotten_skills = self.get_forgotten_skills()
        can_relearn = any(s['id'] == skill_id for s in forgotten_skills)
        
        if not can_relearn:
            return False
        
        if len(self.learned_skills) >= 4:
            return False
        
        already_learned = any(ls.skill_id == skill_id for ls in self.learned_skills)
        if already_learned:
            return False
        
        skill_data = self._db.get_skill(skill_id)
        if not skill_data:
            return False
        
        new_skill = LearnedSkill(
            skill_id=skill_id,
            current_pp=skill_data['max_uses'],
            max_pp=skill_data['max_uses']
        )
        self.learned_skills.append(new_skill)
        
        self._db.remove_forgotten_skill(self.unique_id, skill_id)
        self._signals.skill_relearned.emit(self.unique_id, skill_data['name'])
        self.save()
        return True
    
    def add_new_skill(self, skill_id: int) -> Optional[int]:
        skill_data = self._db.get_skill(skill_id)
        if not skill_data:
            return None
        
        already_learned = any(ls.skill_id == skill_id for ls in self.learned_skills)
        if already_learned:
            return None
        
        if len(self.learned_skills) < 4:
            new_skill = LearnedSkill(
                skill_id=skill_id,
                current_pp=skill_data['max_uses'],
                max_pp=skill_data['max_uses']
            )
            self.learned_skills.append(new_skill)
            self._signals.skill_learned.emit(self.unique_id, skill_data['name'])
            self.save()
            return None
        else:
            return skill_id
    
    def get_held_item(self) -> Optional[Dict]:
        if self.held_item_id:
            return self._db.get_item(self.held_item_id)
        return None
    
    def equip_held_item(self, item_id: str) -> bool:
        from items import InventoryManager
        inv = InventoryManager()
        if inv.get_quantity(item_id) <= 0:
            return False
        
        if self.held_item_id:
            inv.add_item(self.held_item_id, 1)
        
        inv.remove_item(item_id, 1)
        self.held_item_id = item_id
        self._signals.held_item_changed.emit(self.unique_id, item_id)
        self.save()
        return True
    
    def unequip_held_item(self) -> bool:
        if not self.held_item_id:
            return False
        
        from items import InventoryManager
        inv = InventoryManager()
        inv.add_item(self.held_item_id, 1)
        
        old_item_id = self.held_item_id
        self.held_item_id = None
        self._signals.held_item_changed.emit(self.unique_id, None)
        self.save()
        return True


import pygame
from config import WHITE, BLACK, GRAY, LIGHT_GRAY, DARK_GRAY, ORANGE, RED, GREEN


class SkillSelectionModal:
    def __init__(self, screen: pygame.Surface, pet: 'Pet', new_skill_id: int):
        self.screen = screen
        self.pet = pet
        self.new_skill_id = new_skill_id
        
        self.db = DatabaseManager()
        
        new_skill_data = self.db.get_skill(new_skill_id)
        self.new_skill_name = new_skill_data.get('name', '未知') if new_skill_data else '未知'
        
        self.width = 500
        self.height = 450
        self.x = (screen.get_width() - self.width) // 2
        self.y = (screen.get_height() - self.height) // 2
        
        self.rect = pygame.Rect(self.x, self.y, self.width, self.height)
        
        self.font_large = pygame.font.Font(None, 36)
        self.font_medium = pygame.font.Font(None, 28)
        self.font_small = pygame.font.Font(None, 22)
        
        self.selected_index: Optional[int] = None
        self.result: Optional[int] = None
        self.cancelled = False
        
        self._init_buttons()
    
    def _init_buttons(self):
        self.skill_buttons = []
        button_width = 460
        button_height = 60
        
        for i in range(4):
            if i < len(self.pet.learned_skills):
                skill = self.pet.learned_skills[i]
                skill_data = self.db.get_skill(skill.skill_id)
                skill_name = skill_data.get('name', '未知') if skill_data else '未知'
                skill_pp = f"PP: {skill.current_pp}/{skill.max_pp}"
            else:
                skill_name = "无"
                skill_pp = ""
            
            button_rect = pygame.Rect(
                self.x + 20,
                self.y + 130 + i * (button_height + 10),
                button_width,
                button_height
            )
            
            self.skill_buttons.append((button_rect, skill_name, skill_pp, i))
        
        self.cancel_button = pygame.Rect(
            self.x + 20,
            self.y + self.height - 60,
            100,
            40
        )
    
    def render(self):
        overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))
        
        pygame.draw.rect(self.screen, WHITE, self.rect, border_radius=15)
        pygame.draw.rect(self.screen, ORANGE, self.rect, 4, border_radius=15)
        
        title = self.font_large.render('学习新技能', True, ORANGE)
        title_rect = title.get_rect(midtop=(self.x + self.width // 2, self.y + 15))
        self.screen.blit(title, title_rect)
        
        new_skill_text = self.font_medium.render(
            f'要学习的技能: {self.new_skill_name}', 
            True, GREEN
        )
        new_skill_rect = new_skill_text.get_rect(
            midtop=(self.x + self.width // 2, title_rect.bottom + 15)
        )
        self.screen.blit(new_skill_text, new_skill_rect)
        
        hint_text = self.font_small.render(
            '技能已达4个上限！请选择要遗忘的技能：', 
            True, RED
        )
        hint_rect = hint_text.get_rect(
            midtop=(self.x + self.width // 2, new_skill_rect.bottom + 10)
        )
        self.screen.blit(hint_text, hint_rect)
        
        for button_rect, skill_name, skill_pp, index in self.skill_buttons:
            if index >= len(self.pet.learned_skills):
                pygame.draw.rect(self.screen, LIGHT_GRAY, button_rect, border_radius=8)
                pygame.draw.rect(self.screen, GRAY, button_rect, 2, border_radius=8)
                text = self.font_medium.render('无', True, GRAY)
                text_rect = text.get_rect(center=button_rect.center)
                self.screen.blit(text, text_rect)
                continue
            
            if index == self.selected_index:
                pygame.draw.rect(self.screen, ORANGE, button_rect, border_radius=8)
                pygame.draw.rect(self.screen, RED, button_rect, 3, border_radius=8)
                text_color = WHITE
            else:
                pygame.draw.rect(self.screen, LIGHT_GRAY, button_rect, border_radius=8)
                pygame.draw.rect(self.screen, DARK_GRAY, button_rect, 2, border_radius=8)
                text_color = BLACK
            
            name_text = self.font_medium.render(skill_name, True, text_color)
            name_rect = name_text.get_rect(midleft=(button_rect.x + 15, button_rect.centery - 8))
            self.screen.blit(name_text, name_rect)
            
            pp_text = self.font_small.render(skill_pp, True, text_color)
            pp_rect = pp_text.get_rect(midleft=(button_rect.x + 15, button_rect.centery + 12))
            self.screen.blit(pp_text, pp_rect)
            
            forget_text = self.font_small.render('点击遗忘', True, RED if index != self.selected_index else GRAY)
            forget_rect = forget_text.get_rect(midright=(button_rect.right - 15, button_rect.centery))
            self.screen.blit(forget_text, forget_rect)
        
        pygame.draw.rect(self.screen, GRAY, self.cancel_button, border_radius=8)
        pygame.draw.rect(self.screen, DARK_GRAY, self.cancel_button, 2, border_radius=8)
        cancel_text = self.font_medium.render('取消', True, WHITE)
        cancel_rect = cancel_text.get_rect(center=self.cancel_button.center)
        self.screen.blit(cancel_text, cancel_rect)
    
    def handle_click(self, pos: tuple) -> Optional[str]:
        if self.cancel_button.collidepoint(pos):
            self.cancelled = True
            return 'cancel'
        
        for button_rect, skill_name, skill_pp, index in self.skill_buttons:
            if index >= len(self.pet.learned_skills):
                continue
            
            if button_rect.collidepoint(pos):
                self.selected_index = index
                return None
        
        if self.selected_index is not None:
            confirm_rect = pygame.Rect(
                self.x + self.width - 120,
                self.y + self.height - 60,
                100,
                40
            )
            if confirm_rect.collidepoint(pos):
                self.result = self.selected_index
                return 'confirm'
        
        return None
    
    def update(self):
        pass
    
    def get_result(self) -> Tuple[Optional[int], bool]:
        return self.result, self.cancelled


def show_skill_selection_modal(
    screen: pygame.Surface, 
    pet: 'Pet', 
    new_skill_id: int,
    clock: pygame.time.Clock,
    fps: int = 60
) -> Tuple[Optional[int], bool]:
    modal = SkillSelectionModal(screen, pet, new_skill_id)
    
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None, True
            
            if event.type == pygame.MOUSEBUTTONDOWN:
                pos = pygame.mouse.get_pos()
                result = modal.handle_click(pos)
                
                if result == 'cancel':
                    return None, True
                elif result == 'confirm':
                    return modal.get_result()
                
                if modal.selected_index is not None:
                    confirm_rect = pygame.Rect(
                        modal.x + modal.width - 120,
                        modal.y + modal.height - 60,
                        100,
                        40
                    )
                    pygame.draw.rect(screen, GREEN, confirm_rect, border_radius=8)
                    pygame.draw.rect(screen, DARK_GRAY, confirm_rect, 2, border_radius=8)
                    confirm_text = modal.font_medium.render('确认', True, WHITE)
                    confirm_rect_text = confirm_text.get_rect(center=confirm_rect.center)
                    screen.blit(confirm_text, confirm_rect_text)
        
        modal.render()
        
        if modal.selected_index is not None:
            confirm_rect = pygame.Rect(
                modal.x + modal.width - 120,
                modal.y + modal.height - 60,
                100,
                40
            )
            pygame.draw.rect(screen, GREEN, confirm_rect, border_radius=8)
            pygame.draw.rect(screen, DARK_GRAY, confirm_rect, 2, border_radius=8)
            confirm_text = modal.font_medium.render('确认', True, WHITE)
            confirm_rect_text = confirm_text.get_rect(center=confirm_rect.center)
            screen.blit(confirm_text, confirm_rect_text)
        
        pygame.display.flip()
        clock.tick(fps)
