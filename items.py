import json
from typing import Dict, Optional, List, Any
from dataclasses import dataclass, field

from config import ITEM_TYPES
from database import DatabaseManager
from signals import GameSignals


@dataclass
class ItemEffect:
    heal_amount: int = 0
    heal_type: str = 'hp'
    pp_restore: int = 0
    single_skill: bool = False
    revive: bool = False
    hp_percent: float = 0.0
    affection_gain: int = 0
    evolve_pets: List[str] = field(default_factory=list)
    new_form: str = ''
    effect: str = ''
    chance: float = 0.0
    boost: float = 0.0
    cost: float = 0.0
    skill_id: int = 0
    speed_boost: int = 0
    priority_chance: float = 0.0
    power_boost: float = 0.0
    hp_cost_per_attack: float = 0.0
    survive_kill: bool = False


class Item:
    _registry: Dict[str, type] = {}
    
    def __init_subclass__(cls, item_type: str = None, **kwargs):
        super().__init_subclass__(**kwargs)
        if item_type:
            cls._registry[item_type] = cls
    
    def __init__(self, item_data: Dict):
        self.item_id: str = item_data.get('item_id', '')
        self.name: str = item_data.get('name', '')
        self.item_type: str = item_data.get('item_type', '')
        self.description: str = item_data.get('description', '')
        self.value: int = item_data.get('value', 0)
        self.icon_path: Optional[str] = item_data.get('icon_path')
        
        effect_data = item_data.get('effect_data', {})
        if isinstance(effect_data, str):
            effect_data = json.loads(effect_data)
        self.effect = ItemEffect(
            heal_amount=effect_data.get('heal_amount', 0),
            heal_type=effect_data.get('heal_type', 'hp'),
            pp_restore=effect_data.get('pp_restore', 0),
            single_skill=effect_data.get('single_skill', False),
            revive=effect_data.get('revive', False),
            hp_percent=effect_data.get('hp_percent', 0.0),
            affection_gain=effect_data.get('affection_gain', 0),
            evolve_pets=effect_data.get('evolve_pets', []),
            new_form=effect_data.get('new_form', ''),
            effect=effect_data.get('effect', ''),
            chance=effect_data.get('chance', 0.0),
            boost=effect_data.get('boost', 0.0),
            cost=effect_data.get('cost', 0.0),
            skill_id=effect_data.get('skill_id', 0),
            speed_boost=effect_data.get('speed_boost', 0),
            priority_chance=effect_data.get('chance', 0.0) if effect_data.get('effect') == 'priority_chance' else 0.0,
            power_boost=effect_data.get('boost', 0.0) if effect_data.get('effect') == 'power_boost_hp_cost' else 0.0,
            hp_cost_per_attack=effect_data.get('cost', 0.0) if effect_data.get('effect') == 'power_boost_hp_cost' else 0.0,
            survive_kill=effect_data.get('effect') == 'survive_kill'
        )
        
        self._db = DatabaseManager()
        self._signals = GameSignals()
    
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        return True
    
    def use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if not self.can_use(pet, **kwargs):
            return False
        success = self._do_use(pet, **kwargs)
        if success:
            self._signals.item_used.emit(self.item_id, pet.unique_id if pet else None)
        return success
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        return True
    
    def get_display_name(self) -> str:
        return self.name
    
    def get_type_name(self) -> str:
        return ITEM_TYPES.get(self.item_type, self.item_type)
    
    @classmethod
    def create_from_data(cls, item_data: Dict) -> 'Item':
        item_type = item_data.get('item_type', '')
        item_class = cls._registry.get(item_type, Item)
        return item_class(item_data)
    
    @classmethod
    def load(cls, item_id: str) -> Optional['Item']:
        db = DatabaseManager()
        item_data = db.get_item(item_id)
        if item_data:
            return cls.create_from_data(item_data)
        return None


class EvolutionItem(Item, item_type='evolution'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        if in_battle:
            return False
        if pet is None:
            return False
        if pet.get_display_name() not in self.effect.evolve_pets:
            return False
        return True
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        base_pet = self._db.get_base_pet(pet.base_name)
        if not base_pet:
            return False
        
        target_name = self.effect.new_form
        if not target_name:
            return False
        
        if base_pet.get('branch1_name') == target_name:
            pet.current_stage = 'branch1'
            if base_pet.get('branch1_type'):
                pet.pet_type = base_pet['branch1_type']
        elif base_pet.get('branch2_name') == target_name:
            pet.current_stage = 'branch2'
            if base_pet.get('branch2_type'):
                pet.pet_type = base_pet['branch2_type']
        else:
            return False
        
        pet.save()
        self._signals.pet_evolved.emit(pet.unique_id, pet.current_stage)
        return True


class BattleItem(Item, item_type='battle'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        if self.effect.revive:
            return in_battle and pet is not None
        if self.effect.heal_amount > 0 or self.effect.pp_restore > 0:
            return pet is not None
        return True
    
    def _do_use(self, pet: 'Pet' = None, skill_index: int = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        if self.effect.revive:
            if pet.stats.hp > 0:
                return False
            if self.effect.hp_percent > 0:
                heal_amount = int(pet.stats.max_hp * self.effect.hp_percent)
                pet.stats.hp = heal_amount
                pet.status_ailment = None
                pet.save()
                return True
            return False
        
        if self.effect.heal_amount > 0:
            if self.effect.heal_type == 'hp_full':
                pet.stats.hp = pet.stats.max_hp
            else:
                pet.stats.hp = min(pet.stats.max_hp, pet.stats.hp + self.effect.heal_amount)
            pet.save()
            return True
        
        if self.effect.pp_restore > 0:
            if self.effect.single_skill:
                if skill_index is None or skill_index < 0 or skill_index >= len(pet.learned_skills):
                    return False
                skill = pet.learned_skills[skill_index]
                skill.current_pp = min(skill.max_pp, skill.current_pp + self.effect.pp_restore)
            else:
                for skill in pet.learned_skills:
                    skill.current_pp = skill.max_pp
            pet.save()
            return True
        
        return False


class HeldItem(Item, item_type='held'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        return pet is not None and not in_battle
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        self._db.set_pet_held_item(pet.unique_id, self.item_id)
        self._signals.held_item_changed.emit(pet.unique_id, self.item_id)
        return True


class FoodItem(Item, item_type='food'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        return pet is not None and not in_battle
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        if self.effect.affection_gain > 0:
            pet.add_affection(self.effect.affection_gain)
            self._signals.affection_changed.emit(pet.unique_id, pet.affection)
        
        return True


class SkillMachineItem(Item, item_type='skill_machine'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        if in_battle:
            return False
        if pet is None:
            return False
        if len(pet.learned_skills) >= 4:
            return True
        for skill in pet.learned_skills:
            if skill.skill_id == self.effect.skill_id:
                return False
        return True
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        skill_data = self._db.get_skill(self.effect.skill_id)
        if not skill_data:
            return False
        
        already_learned = any(
            s.skill_id == self.effect.skill_id for s in pet.learned_skills
        )
        if already_learned:
            return False
        
        from pet import LearnedSkill
        new_skill = LearnedSkill(
            skill_id=self.effect.skill_id,
            current_pp=skill_data['max_uses'],
            max_pp=skill_data['max_uses']
        )
        pet.learned_skills.append(new_skill)
        pet.save()
        
        self._signals.skill_learned.emit(pet.unique_id, skill_data['name'])
        return True


class InventoryManager:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._db = DatabaseManager()
        self._signals = GameSignals()
    
    def get_inventory(self) -> List[Dict]:
        return self._db.get_inventory()
    
    def get_quantity(self, item_id: str) -> int:
        return self._db.get_item_quantity(item_id)
    
    def add_item(self, item_id: str, quantity: int = 1) -> bool:
        success = self._db.add_item_to_inventory(item_id, quantity)
        if success:
            self._signals.item_added.emit(item_id, quantity)
        return success
    
    def remove_item(self, item_id: str, quantity: int = 1) -> bool:
        success = self._db.remove_item_from_inventory(item_id, quantity)
        if success:
            self._signals.item_removed.emit(item_id, quantity)
        return success
    
    def use_item(self, item_id: str, pet: 'Pet' = None, **kwargs) -> bool:
        quantity = self.get_quantity(item_id)
        if quantity <= 0:
            return False
        
        item = Item.load(item_id)
        if not item:
            return False
        
        in_battle = kwargs.get('in_battle', False)
        if not item.can_use(pet, in_battle):
            return False
        
        success = item.use(pet, **kwargs)
        if success:
            if item.item_type != 'held':
                self.remove_item(item_id, 1)
        return success
    
    def get_items_by_type(self, item_type: str) -> List[Dict]:
        inventory = self.get_inventory()
        return [item for item in inventory if item.get('item_type') == item_type]
    
    def get_held_item(self, pet_unique_id: str) -> Optional[Item]:
        item_data = self._db.get_pet_held_item(pet_unique_id)
        if item_data:
            return Item.create_from_data(item_data)
        return None
    
    def equip_held_item(self, pet_unique_id: str, item_id: str) -> bool:
        if self.get_quantity(item_id) <= 0:
            return False
        self._db.set_pet_held_item(pet_unique_id, item_id)
        self.remove_item(item_id, 1)
        self._signals.held_item_changed.emit(pet_unique_id, item_id)
        return True
    
    def unequip_held_item(self, pet_unique_id: str) -> bool:
        current_item = self._db.get_pet_held_item(pet_unique_id)
        if current_item:
            self._db.set_pet_held_item(pet_unique_id, None)
            self.add_item(current_item['item_id'], 1)
            self._signals.held_item_changed.emit(pet_unique_id, None)
            return True
        return False


import pygame
from config import (
    WHITE, BLACK, GRAY, LIGHT_GRAY, DARK_GRAY,
    ORANGE, BLUE, GREEN, RED, YELLOW, PURPLE
)


class ItemDetailPopup:
    def __init__(self, screen: pygame.Surface, item_data: Dict, x: int, y: int):
        self.screen = screen
        self.item_data = item_data
        self.item = Item.create_from_data(item_data)
        
        self.width = 300
        self.height = 250
        self.x = min(x, screen.get_width() - self.width - 10)
        self.y = min(y, screen.get_height() - self.height - 10)
        
        self.rect = pygame.Rect(self.x, self.y, self.width, self.height)
        
        self.close_button = pygame.Rect(self.x + self.width - 40, self.y + 5, 35, 35)
        self.use_button = pygame.Rect(self.x + 50, self.y + self.height - 50, 200, 40)
        
        self.font_large = pygame.font.Font(None, 32)
        self.font_medium = pygame.font.Font(None, 24)
        self.font_small = pygame.font.Font(None, 20)
    
    def render(self):
        overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 100))
        self.screen.blit(overlay, (0, 0))
        
        pygame.draw.rect(self.screen, WHITE, self.rect, border_radius=15)
        pygame.draw.rect(self.screen, ORANGE, self.rect, 3, border_radius=15)
        
        pygame.draw.rect(self.screen, RED, self.close_button, border_radius=5)
        close_text = self.font_medium.render('×', True, WHITE)
        close_rect = close_text.get_rect(center=self.close_button.center)
        self.screen.blit(close_text, close_rect)
        
        name = self.font_large.render(self.item_data.get('name', '未知'), True, BLACK)
        name_rect = name.get_rect(midtop=(self.x + self.width // 2, self.y + 15))
        self.screen.blit(name, name_rect)
        
        type_name = ITEM_TYPES.get(self.item_data.get('item_type', ''), '未知')
        type_text = self.font_small.render(f'类型: {type_name}', True, GRAY)
        type_rect = type_text.get_rect(midtop=(self.x + self.width // 2, name_rect.bottom + 5))
        self.screen.blit(type_text, type_rect)
        
        quantity = self.item_data.get('quantity', 0)
        qty_text = self.font_small.render(f'数量: {quantity}', True, BLUE)
        qty_rect = qty_text.get_rect(topleft=(self.x + 15, type_rect.bottom + 10))
        self.screen.blit(qty_text, qty_rect)
        
        value = self.item_data.get('value', 0)
        value_text = self.font_small.render(f'价值: {value}', True, GRAY)
        value_rect = value_text.get_rect(topleft=(self.x + 15, qty_rect.bottom + 5))
        self.screen.blit(value_text, value_rect)
        
        description = self.item_data.get('description', '')
        if description:
            words = description.split(' ')
            lines = []
            current_line = ''
            for word in words:
                test_line = current_line + ' ' + word if current_line else word
                test_surface = self.font_small.render(test_line, True, BLACK)
                if test_surface.get_width() > self.width - 30:
                    if current_line:
                        lines.append(current_line)
                    current_line = word
                else:
                    current_line = test_line
            if current_line:
                lines.append(current_line)
            
            y_offset = value_rect.bottom + 10
            for line in lines:
                desc_text = self.font_small.render(line, True, DARK_GRAY)
                desc_rect = desc_text.get_rect(topleft=(self.x + 15, y_offset))
                self.screen.blit(desc_text, desc_rect)
                y_offset += 20
        
        pygame.draw.rect(self.screen, GREEN, self.use_button, border_radius=8)
        pygame.draw.rect(self.screen, DARK_GRAY, self.use_button, 2, border_radius=8)
        
        use_text = self.font_medium.render('使用道具', True, WHITE)
        use_rect = use_text.get_rect(center=self.use_button.center)
        self.screen.blit(use_text, use_rect)
    
    def handle_click(self, pos: tuple) -> Optional[str]:
        if self.close_button.collidepoint(pos):
            return 'close'
        if self.use_button.collidepoint(pos):
            return 'use'
        return None


class InventoryUI:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        
        self.db = DatabaseManager()
        self.signals = GameSignals()
        self.inventory_manager = InventoryManager()
        
        self.font_large = pygame.font.Font(None, 48)
        self.font_medium = pygame.font.Font(None, 32)
        self.font_small = pygame.font.Font(None, 24)
        
        self.selected_item_index: Optional[int] = None
        self.detail_popup: Optional[ItemDetailPopup] = None
        
        self.selected_pet: Optional['Pet'] = None
        
        self._init_ui()
        self._refresh_inventory()
    
    def _init_ui(self):
        self.back_button = pygame.Rect(20, 20, 100, 50)
        
        self.cols = 5
        self.rows = 4
        self.cell_size = 70
        self.cell_gap = 10
        
        grid_width = self.cols * self.cell_size + (self.cols - 1) * self.cell_gap
        grid_height = self.rows * self.cell_size + (self.rows - 1) * self.cell_gap
        
        self.grid_x = (self.width - grid_width) // 2
        self.grid_y = 120
        
        self.item_cells = []
        for row in range(self.rows):
            for col in range(self.cols):
                x = self.grid_x + col * (self.cell_size + self.cell_gap)
                y = self.grid_y + row * (self.cell_size + self.cell_gap)
                self.item_cells.append(pygame.Rect(x, y, self.cell_size, self.cell_size))
        
        self.filter_buttons = []
        filter_labels = ['全部', '进化', '战斗', '携带', '食物']
        filter_types = [None, 'evolution', 'battle', 'held', 'food']
        filter_width = 80
        filter_height = 35
        filter_start_x = (self.width - (filter_width * 5 + 10 * 4)) // 2
        
        for i, (label, item_type) in enumerate(zip(filter_labels, filter_types)):
            btn_rect = pygame.Rect(
                filter_start_x + i * (filter_width + 10),
                self.grid_y + grid_height + 20,
                filter_width,
                filter_height
            )
            self.filter_buttons.append((btn_rect, item_type, label))
        
        self.active_filter: Optional[str] = None
    
    def _refresh_inventory(self):
        self.inventory = self.inventory_manager.get_inventory()
        self.filtered_inventory = self._apply_filter()
    
    def _apply_filter(self) -> List[Dict]:
        if self.active_filter is None:
            return self.inventory
        return [item for item in self.inventory if item.get('item_type') == self.active_filter]
    
    def set_selected_pet(self, pet: 'Pet'):
        self.selected_pet = pet
    
    def render(self):
        self.screen.fill((245, 245, 250))
        
        title = self.font_large.render('背包', True, ORANGE)
        title_rect = title.get_rect(center=(self.width // 2, 60))
        pygame.draw.rect(self.screen, WHITE, (title_rect.x - 20, title_rect.y - 10, 
                                               title_rect.width + 40, title_rect.height + 20),
                        border_radius=10)
        self.screen.blit(title, title_rect)
        
        pygame.draw.rect(self.screen, ORANGE, self.back_button, border_radius=10)
        back_text = self.font_medium.render('返回', True, WHITE)
        back_rect = back_text.get_rect(center=self.back_button.center)
        self.screen.blit(back_text, back_rect)
        
        for i, cell in enumerate(self.item_cells):
            if i < len(self.filtered_inventory):
                item_data = self.filtered_inventory[i]
                item_type = item_data.get('item_type', '')
                
                type_colors = {
                    'evolution': ORANGE,
                    'battle': GREEN,
                    'held': BLUE,
                    'food': (255, 200, 150),
                    'skill_machine': PURPLE
                }
                
                bg_color = type_colors.get(item_type, LIGHT_GRAY)
                
                pygame.draw.rect(self.screen, bg_color, cell, border_radius=8)
                pygame.draw.rect(self.screen, DARK_GRAY, cell, 2, border_radius=8)
                
                if i == self.selected_item_index:
                    pygame.draw.rect(self.screen, YELLOW, cell, 3, border_radius=8)
                
                name = item_data.get('name', '')[:6]
                name_text = self.font_small.render(name, True, BLACK)
                name_rect = name_text.get_rect(center=(cell.centerx, cell.centery - 10))
                self.screen.blit(name_text, name_rect)
                
                quantity = item_data.get('quantity', 0)
                qty_text = self.font_small.render(f'×{quantity}', True, DARK_GRAY)
                qty_rect = qty_text.get_rect(center=(cell.centerx, cell.centery + 15))
                self.screen.blit(qty_text, qty_rect)
            else:
                pygame.draw.rect(self.screen, LIGHT_GRAY, cell, border_radius=8)
                pygame.draw.rect(self.screen, GRAY, cell, 1, border_radius=8)
        
        for btn_rect, filter_type, label in self.filter_buttons:
            if filter_type == self.active_filter:
                pygame.draw.rect(self.screen, ORANGE, btn_rect, border_radius=8)
                text_color = WHITE
            else:
                pygame.draw.rect(self.screen, LIGHT_GRAY, btn_rect, border_radius=8)
                text_color = BLACK
            
            pygame.draw.rect(self.screen, DARK_GRAY, btn_rect, 2, border_radius=8)
            
            text = self.font_small.render(label, True, text_color)
            text_rect = text.get_rect(center=btn_rect.center)
            self.screen.blit(text, text_rect)
        
        count_text = self.font_medium.render(f'物品数: {len(self.filtered_inventory)}', True, GRAY)
        count_rect = count_text.get_rect(bottomright=(self.width - 20, self.height - 20))
        self.screen.blit(count_text, count_rect)
        
        if self.detail_popup:
            self.detail_popup.render()
    
    def handle_click(self, pos: tuple) -> Optional[str]:
        if self.detail_popup:
            result = self.detail_popup.handle_click(pos)
            if result == 'close':
                self.detail_popup = None
                return None
            elif result == 'use':
                self._use_selected_item()
                self.detail_popup = None
                return None
        
        if self.back_button.collidepoint(pos):
            return 'back'
        
        for btn_rect, filter_type, label in self.filter_buttons:
            if btn_rect.collidepoint(pos):
                self.active_filter = filter_type
                self.filtered_inventory = self._apply_filter()
                self.selected_item_index = None
                return None
        
        for i, cell in enumerate(self.item_cells):
            if cell.collidepoint(pos) and i < len(self.filtered_inventory):
                self.selected_item_index = i
                item_data = self.filtered_inventory[i]
                
                mouse_x, mouse_y = pos
                self.detail_popup = ItemDetailPopup(
                    self.screen, 
                    item_data, 
                    mouse_x + 20, 
                    mouse_y - 50
                )
                return None
        
        return None
    
    def _use_selected_item(self):
        if self.selected_item_index is None:
            return
        
        item_data = self.filtered_inventory[self.selected_item_index]
        item_id = item_data.get('item_id')
        
        if not item_id:
            return
        
        if self.selected_pet:
            success = self.inventory_manager.use_item(item_id, self.selected_pet)
            if success:
                self._refresh_inventory()
                if self.active_filter:
                    self.filtered_inventory = self._apply_filter()
                if self.selected_item_index >= len(self.filtered_inventory):
                    self.selected_item_index = None
    
    def update(self):
        pass
